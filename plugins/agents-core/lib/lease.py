"""`at lease`: host-wide single-holder leases on shared resources (a port, a device, the full suite).

One JSON file per resource under AGENTS_LEASE_DIR, every read and write under flock on a lock file there.
A taker that passes `--wait MIN` joins the resource's queue (`<resource>.queue`, first come first served) and
gets the lease when it is free and nobody queued before it; a taker without `--wait` is refused while others queue.
States: held, overdue (TTL passed, holder alive: still held), owed (holder gone, restore flag: stays
unavailable until `clear --restored`), free (no file, or holder gone without restore flag).
Resources a repo or host declares (`.agents/resources.json` up from the working directory, and
`$XDG_CONFIG_HOME/agents-template/resources.json`) carry command patterns. The plugin ships one default, `suite`
(full test suites and heavy builds, see DEFAULT_SUITE); a repo or host entry of the same name replaces it and
`"suite": null` turns it off. `at lease guard`, called by hooks/resource-lease.sh before a shell command, checks it
against them. The default `suite` and any entry with `"wrap": true` are never leased automatically: the guard refuses
a matching command that does not run through `at lease run <res> --wait MIN -- CMD` (or take the lease) and prints
that command; the default also refuses unbounded workers, inside the wrapped command too. Any other declared
resource gives the session that runs a matching command an automatic lease, renewed on every later matching command
and freed after `idle_minutes` without one; a session that does not hold it is refused with the holder and the queue.
Takeover, declared resources only (their use is visible): a `take` lease that is overdue and saw no matching command
for `idle_minutes`, or an owed one, passes to the next taker. The entry's `restore` command runs first, in the
directory that holds `.agents/`; when it fails the resource is owed. A lease taken with `--restore` passes only when
the entry has a `restore` command. `at lease run` leases never pass: their process is the use.
Long-lived holds: a declared resource (a preview, a dev server, a lab host) is held for a task with
`at lease take <res> --for ID [--serve]`, beyond the command that took it. An entry with `"kind": "service"` or
`"host"` needs no `match` and may carry `port`, `serve`, `stop`, `health` (command or URL), `url`, `restore` and
`max_hours` (the TTL, default 24). Only a `take` of the declared entry takes such a hold over: by the overdue or owed rule above, or when the
holder's task is archived or closed. It runs `stop` first (without one, ends the served process it recorded, only
while its command line is unchanged), then `restore`. `release` ends what `--serve` started and runs `restore`.
Exit codes: 0 ok, 2 usage, 3 refused. stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import http.client
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

NAME = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
TASK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")  # also keeps glob characters out of the ledger lookup


def session_source() -> str:
    if os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return "claude"
    if os.environ.get("CODEX_SESSION_ID"):
        return "codex"
    return ""


def session_id() -> str:
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CODEX_SESSION_ID") or ""


def lease_dir() -> Path:
    d = os.environ.get("AGENTS_LEASE_DIR")
    if d:
        return Path(d)
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "agents-template" / "leases"


def start_time(pid: int):
    """Field 22 of /proc/<pid>/stat (read after the last ')': the command name may hold spaces); None without /proc."""
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def alive(rec: dict) -> bool:
    pid = rec.get("pid")
    if not isinstance(pid, int) or pid <= 0:  # 0 and -1 name process groups and would read as alive
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    if rec.get("pid_start") is not None:
        now = start_time(pid)
        return now is None or now == rec["pid_start"]  # a different start time: the pid was reused
    return True


def cmdline(pid: int):
    try:
        return [os.fsdecode(a) for a in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")[:-1]]
    except OSError:
        return None


def served_running(served) -> bool:
    """The recorded served process still runs: same pid, start time and command line. Without /proc: never."""
    return bool(served) and start_time(served["pid"]) == served["start"] is not None and cmdline(served["pid"]) == served["argv"]


def state_of(rec: dict) -> str:
    if rec.get("owed"):  # a takeover's restore command failed
        return "owed"
    if rec.get("service") and rec["pid"] <= 0:  # no session pid to watch: it ends by release, task close or TTL
        return "overdue" if time.time() > rec["start"] + rec["ttl"] * 60 else "held"
    if rec.get("auto"):  # taken by `guard`: lives by use, not by a process
        return "held" if time.time() < rec.get("last_use", rec["start"]) + rec["ttl"] * 60 else "free"
    if alive(rec):
        return "overdue" if time.time() > rec["start"] + rec["ttl"] * 60 else "held"
    return "owed" if rec.get("restore") or rec.get("cleanup") or served_running(rec.get("served")) else "free"


def me(own_pid: bool = False) -> dict:
    # `take` records CLAUDE_PID (else the parent). In a background session CLAUDE_PID is a shared daemon
    # that outlives the session, so such a lease ends by release or TTL (overdue), never by "holder gone".
    # `run` records its own pid: that lease lives exactly as long as the `at lease run` process.
    pid = os.getpid() if own_pid else int(os.environ.get("CLAUDE_PID") or 0) or os.getppid()
    return {"session": session_id() or None, "pid": pid, "pid_start": start_time(pid)}


def is_holder(rec: dict, own_pid: bool = False) -> bool:
    m = me(own_pid)
    if rec.get("service") and not rec.get("session"):  # taken outside a session: the checkout is the holder
        return not m["session"] and rec.get("checkout") == checkouts()[0]
    if own_pid:  # `run`: this process is the holder; a shared session id says nothing about two commands of one session
        return m["pid"] == rec.get("pid") and m["pid_start"] == rec.get("pid_start")
    if m["session"] and rec.get("session"):
        return m["session"] == rec["session"]  # sessions may share a CLAUDE_PID: ids alone decide
    if rec.get("session"):
        return False
    return m["pid"] == rec.get("pid") and m["pid_start"] == rec.get("pid_start")


def printable(value) -> str:
    """A declared or recorded value without control characters: it reaches a terminal."""
    return "".join(c for c in str(value) if c.isprintable())


def describe(res: str, rec: dict) -> str:
    left = int(rec.get("last_use" if rec.get("auto") else "start", rec["start"]) + rec["ttl"] * 60 - time.time())
    when = f"{left // 60} min left" if left >= 0 else f"{-left // 60} min over"
    if rec.get("auto"):
        when = f"automatic, freed after {rec['ttl']:g} min without use ({max(left, 0) // 60} min left)"
    who = f"session {rec['session']}" if rec.get("session") else f"pid {rec.get('pid')}"
    if rec.get("service"):
        when += f", age {span(time.time() - rec.get('claimed', rec['start']))}" + (f", {printable(rec['url'])}" if rec.get("url") else "")
    return f"lease: {res} is {state_of(rec)}, holder {who}, task {rec.get('task') or '-'}, {when}"


class LockBusy(Exception):
    """The lease table lock stayed taken for the whole bounded wait."""


@contextlib.contextmanager
def locked(wait=None):
    """The lease table under flock. `wait` (seconds) bounds the acquisition: LockBusy after it; None blocks."""
    d = lease_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ".lock", "a") as fh:
        if wait is None:
            fcntl.flock(fh, fcntl.LOCK_EX)
        else:
            end = time.monotonic() + wait
            while True:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() >= end:
                        raise LockBusy(f"lease: the lease table stayed locked for {wait:g} s") from None
                    time.sleep(0.05)
        yield d


def sane(rec: dict) -> dict:
    """Drop a malformed `served` or `cleanup` value; a served pid of 1 or less would signal everything."""
    s = rec.get("served")
    if not (isinstance(s, dict) and type(s.get("pid")) is int and s["pid"] > 1 and type(s.get("start")) in (int, type(None))
            and isinstance(s.get("argv"), list) and all(isinstance(a, str) for a in s["argv"])):
        rec.pop("served", None)
    if not isinstance(rec.get("cleanup"), dict):
        rec.pop("cleanup", None)
    return rec


def read(d: Path, res: str):
    """The record and its state; a stale (free) file is removed here."""
    p = d / f"{res}.json"
    try:
        rec = json.loads(p.read_text())
    except (OSError, ValueError):
        return None, "free"
    ok = isinstance(rec, dict) and isinstance(rec.get("pid"), int) and all(
        isinstance(rec.get(k), (int, float)) and not isinstance(rec.get(k), bool) for k in ("start", "ttl"))
    if not ok:  # damaged record: free
        p.unlink(missing_ok=True)
        return None, "free"
    sane(rec)
    st = state_of(rec)
    if st == "free":
        p.unlink(missing_ok=True)
        return None, "free"
    return rec, st


def write(d: Path, res: str, rec: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(rec, fh)
        os.replace(tmp, d / f"{res}.json")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def waiters(d: Path, res: str, drop=None, add=None) -> list:
    """The live queue of <res>, oldest first, after removing `drop` and appending `add`; dead waiters are pruned."""
    p = d / f"{res}.queue"
    try:
        old = json.loads(p.read_text())
    except (OSError, ValueError):
        old = []
    same = lambda a, b: a.get("pid") == b.get("pid") and a.get("pid_start") == b.get("pid_start")
    q = [w for w in old if isinstance(w, dict) and alive(w) and not (drop and same(w, drop))]
    if add and not any(same(w, add) for w in q):
        q.append(add)
    if q != old:
        if q:
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
            with os.fdopen(fd, "w") as fh:
                json.dump(q, fh)
            os.replace(tmp, p)
        else:
            p.unlink(missing_ok=True)
    return q


def queue_text(q: list) -> str:
    return f"; {len(q)} waiting ({', '.join(str(w.get('task') or w.get('session') or w.get('pid')) for w in q)})" if q else ""


def checkouts(cwd: str = ".") -> tuple:
    """(checkout, main worktree) of `cwd`; both are `cwd` itself outside git."""
    def git(*a):
        p = subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True)
        return p.stdout.strip() if p.returncode == 0 else ""
    top = git("rev-parse", "--show-toplevel") or str(Path(cwd).resolve())
    listed = git("worktree", "list", "--porcelain").split("\n")[0]
    return top, listed.removeprefix("worktree ") or top


def task_closed(rec: dict) -> bool:
    """The holder's task is archived in its ledger, or (no task file) its run state is committed with every row done."""
    task = rec.get("task")
    if not task or not TASK.match(task):
        return False
    roots = [Path(r) for r in dict.fromkeys((rec.get("checkout"), rec.get("repo"))) if r and Path(r).is_dir()]
    is_open = False
    for root in roots:
        ledger = root / "docs" / "tasks_manager"
        here = any((ledger / "_todos").glob(f"{task}-*.md"))
        if not here and any((ledger / "_todos_archived").glob(f"{task}-*.md")):
            return True
        is_open = is_open or here
    if is_open:
        return False
    for root in roots:
        for runs in ("docs/tasks_manager/_runs", "docs/_plans/_runs"):
            state = root / runs / task / "state.md"
            if state.is_file():
                rows = re.findall(r"^\|\s*\d+[a-z]?\s*\|\s*([^|]*?)\s*\|", state.read_text(errors="replace"), re.M)
                git = ["git", "-C", str(root)]
                return (bool(rows) and set(rows) == {"committed"}
                        and subprocess.run([*git, "ls-files", "--error-unmatch", str(state)], capture_output=True).returncode == 0
                        and subprocess.run([*git, "diff", "--quiet", "HEAD", "--", str(state)], capture_output=True).returncode == 0)
    return False


def stale(rec: dict, st: str, entry, holding: bool = False) -> bool:
    """May another taker have this lease? See the module text, Takeover."""
    if not entry or rec.get("auto") or rec.get("bound"):
        return False
    service = rec.get("service")
    if service and not holding:  # only a `take` of the declared service stops what the holder left running
        return False
    cleans = entry.get("restore") or (service and (entry.get("stop") or rec.get("served")))
    if (rec.get("restore") or st == "owed") and not cleans:
        return False
    if st == "owed" or (service and task_closed(rec)):
        return True
    idle = time.time() - max(rec.get("last_use", 0), rec["start"])
    return st == "overdue" and idle >= entry["idle_minutes"] * 60


def run_restore(res: str, entry: dict, old: dict, token: str) -> bool:
    """The entry's restore command after a takeover; on failure the resource becomes owed. True when it may be used."""
    if not entry.get("restore"):
        return True
    try:
        ok = subprocess.run(["sh", "-c", entry["restore"]], cwd=entry["root"], stdin=subprocess.DEVNULL,
                            stdout=sys.stderr, timeout=entry["restore_timeout"] * 60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        swap(res, token, {**old, "token": token, "owed": True, "restore": True})
        print(f"lease: {res} could not be restored (`{entry['restore']}` failed); it is owed. The owner restores it, "
              f"then `at lease clear {res} --restored`", file=sys.stderr)
    return ok


def take(res: str, ttl, task=None, reason=None, restore=False, own_pid=False, wait: float = 0, serve=False) -> int:
    """Take <res>, or with `wait` (minutes) queue for it. The waiter is this process: a killed wait leaves the queue."""
    w = {**me(True), "session": session_id() or None, "task": task, "since": time.time()}
    deadline = time.time() + wait * 60
    try:
        poll = max(0.05, float(os.environ.get("AGENTS_LEASE_POLL", "5")))
    except ValueError:
        poll = 5.0
    told = False
    entry = resources(os.getcwd())[0].get(res)
    service = bool(entry and entry.get("kind")) and not own_pid
    if serve and not (service and entry.get("serve")):
        print(f"lease take: {res} declares no service `serve` command in .agents/resources.json", file=sys.stderr)
        return 2
    if service and not task:
        print(f"lease take: {res} is a declared {entry['kind']}; name the task with --for", file=sys.stderr)
        return 2
    ttl = ttl or (entry["max_hours"] * 60 if service else None)
    if not ttl:
        print(f"lease take: --ttl is required ({res} is not a declared service or host)", file=sys.stderr)
        return 2

    def pending(rec: dict) -> dict:
        """What a new record keeps of one whose cleanup has not succeeded yet, marked as being cleaned by this process."""
        kept = {"served": rec["served"]} if rec.get("served") else {}
        return {**kept, "cleanup": {**me(True), "stop": True}}

    def record(**extra) -> dict:
        if service:
            return {**hold_record(entry, task, reason, ttl, restore), **extra}
        return {**me(own_pid), "token": os.urandom(8).hex(), "task": task, "reason": reason, "start": time.time(), "ttl": ttl, "restore": restore,
                **extra, **({"bound": True} if own_pid else {})}

    while True:
        taken_from, mine, refused = None, None, ""
        with locked() as d:
            rec, st = read(d, res)
            q = waiters(d, res)
            first = not q or (q[0]["pid"], q[0].get("pid_start")) == (w["pid"], w["pid_start"])
            # the holder may re-take its own lease to renew the TTL; a free resource goes to the head of the queue
            mine_auto = rec and rec.get("auto") and rec.get("session") and rec["session"] == session_id()
            if rec and service and (refused := foreign(res, rec, entry)):
                pass
            elif rec and busy(rec):
                refused = f"lease: {res} is being cleaned up by pid {rec['cleanup']['pid']}; retry when it ends"
            elif rec and not rec.get("owed") and rec.get("service") and is_holder(rec):
                mine = rec
                if service:  # renew; the running server stays, an interrupted cleanup runs again
                    mine = record(**{k: rec[k] for k in ("claimed", "served", "token") if k in rec})
                    if rec.get("cleanup"):
                        taken_from, mine = rec, {**mine, **pending(rec)}
                    write(d, res, mine)
            elif (rec and not rec.get("owed") and (is_holder(rec, own_pid) or mine_auto)) or (rec is None and first):
                mine = record(**({"token": rec["token"]} if rec and "token" in rec else {}))  # a renew is the same hold
                write(d, res, mine)
            elif rec and first and stale(rec, st, entry, holding=service):
                taken_from = rec
                # a served process stays recorded until it is stopped: a killed take must not forget it
                mine = record(took_from=rec.get("session"), **(pending(rec) if service else {}))
                write(d, res, mine)
            if mine:
                waiters(d, res, drop=w)
        if refused:
            with locked() as d:
                waiters(d, res, drop=w)
            print(refused, file=sys.stderr)
            return 3
        if taken_from:
            again = service and taken_from.get("token") == mine["token"]
            print(f"lease: {res} " + ("interrupted cleanup runs again: " if again else "taken over: ")
                  + describe(res, taken_from).split(" is ", 1)[1], file=sys.stderr, flush=True)
            if service:
                if not cleanup(res, entry, taken_from, stop=True, token=mine["token"]):
                    return 3
                mine = {k: v for k, v in mine.items() if k not in ("served", "cleanup")}
                if not swap(res, mine["token"], mine):
                    return 3
            elif not run_restore(res, entry, taken_from, mine["token"]):
                return 3
        if mine:
            return start_server(res, entry, mine) if serve and not served_running(mine.get("served")) else 0
        with locked() as d:
            rec, st = read(d, res)
            q = waiters(d, res)
            if time.time() >= deadline:
                q = waiters(d, res, drop=w)
                print((describe(res, rec) if rec else f"lease: {res} is free") + queue_text(q)
                      + ("" if not wait else f"; gave up after {wait:g} min"), file=sys.stderr)
                return 3
            q = waiters(d, res, add=w)
            if not told:
                told = True
                print((describe(res, rec) if rec else f"lease: {res} is free") + queue_text(q)
                      + f"; waiting up to {wait:g} min", file=sys.stderr, flush=True)
        time.sleep(min(poll, max(0.0, deadline - time.time())))


def release(res: str, own_pid: bool = False) -> int:
    with locked() as d:
        rec, st = read(d, res)
        if rec is None or (own_pid and rec.get("service")):  # `run` under a service hold leaves the hold
            return 0
        entry = resources(os.getcwd())[0].get(res)
        if not is_holder(rec, own_pid):
            print(f"lease: {res} is not yours to release. " + describe(res, rec), file=sys.stderr)
            return 3
        if not rec.get("service"):
            (d / f"{res}.json").unlink(missing_ok=True)
            return 0
        refused = foreign(res, rec, entry)
        if busy(rec):
            refused = f"lease: {res} is being cleaned up by pid {rec['cleanup']['pid']}; retry when it ends"
        if refused:
            print(refused, file=sys.stderr)
            return 3
        stop = bool(rec.get("served") or (rec.get("cleanup") or {}).get("stop"))
        rec = {**rec, "cleanup": {**me(True), "stop": stop}}
        write(d, res, rec)
    if not cleanup(res, entry or {}, rec, stop=stop, token=rec.get("token")):
        return 3
    swap(res, rec.get("token"), None)
    return 0


def busy(rec: dict) -> bool:
    """A live process runs this record's cleanup: nobody else takes it, renews it or releases it."""
    return alive(rec.get("cleanup") or {})


def repo_of(root: str) -> str:
    """The repository a declaration belongs to: its main worktree, so linked worktrees count as one."""
    return checkouts(root)[1]


def foreign(res: str, rec: dict, entry) -> str:
    """The refusal when the hold was declared by another repository than the caller's `entry`: its `stop` and
    `restore` are not ours to run. "" for the same repository or a plain lease."""
    if not rec.get("service") or (entry and repo_of(entry["root"]) == rec.get("root")):
        return ""
    return f"lease: {res} was taken for {printable(rec.get('root'))}; take it over or release it from that repository"


def swap(res: str, token, new) -> bool:
    """Replace the record (`new` None: remove it) only while it still carries `token`."""
    with locked() as d:
        try:
            current = json.loads((d / f"{res}.json").read_text()).get("token")
        except (OSError, ValueError, AttributeError):
            current = None
        if token is None or current != token:
            return False
        if new is None:
            (d / f"{res}.json").unlink(missing_ok=True)
        else:
            write(d, res, new)
    return True


def shell(entry: dict, command: str) -> bool:
    try:
        return subprocess.run(["sh", "-c", command], cwd=entry["root"], stdin=subprocess.DEVNULL, stdout=sys.stderr,
                              timeout=entry["restore_timeout"] * 60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def end_served(served: dict) -> bool:
    """Terminate the recorded process group; False when it cannot be shown to be gone. A pid that no longer runs the
    recorded command is never signalled."""
    pid = served["pid"]
    if pid <= 1 or not Path("/proc/self/stat").exists():
        print(f"lease: cannot verify pid {pid}; not killed", file=sys.stderr)
        return False
    now = start_time(pid)
    if now is not None and now != served["start"]:  # reused pid; a live group keeps its id, so ours is gone
        print(f"lease: pid {pid} no longer runs the recorded command; not killed", file=sys.stderr)
        return True
    try:
        if not served_running(served) or os.getpgid(pid) != pid:
            end = time.monotonic() + 1  # a group that was just stopped may still wait to be reaped
            while group_alive(pid) and time.monotonic() < end:
                time.sleep(0.05)
            if group_alive(pid):
                print(f"lease: process group {pid} no longer runs the recorded command; not killed", file=sys.stderr)
            return not group_alive(pid)
        # the last check beside the signal: the pid and command come from a file
        if not (type(pid) is int and pid > 1 and pid != os.getpgrp() and served["argv"][:2] == ["sh", "-c"]):
            print(f"lease: pid {pid} is not a `serve` shell; not killed", file=sys.stderr)
            return False
        for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
            os.killpg(pid, sig)
            end = time.monotonic() + wait
            while group_alive(pid) and time.monotonic() < end:
                time.sleep(0.05)
            if not group_alive(pid):
                return True
    except ProcessLookupError:
        return not group_alive(pid)
    except OSError:
        return False
    return False


def cleanup(res: str, entry: dict, rec: dict, stop: bool, token) -> bool:
    """`stop` (or ending the recorded process) then `restore`, outside the table lock; a failure leaves <res> owed
    while the record still carries `token`."""
    ok, what = True, ""
    if stop and entry.get("stop"):
        ok, what = shell(entry, entry["stop"]), entry["stop"]
    if ok and stop and rec.get("served") and (not entry.get("stop") or served_running(rec["served"])
                                             or group_alive(rec["served"]["pid"])):
        ok, what = end_served(rec["served"]), f"kill {rec['served']['pid']}"
    if ok and entry.get("restore"):
        ok, what = shell(entry, entry["restore"]), entry["restore"]
    if not ok:
        owed = {k: v for k, v in rec.items() if k != "cleanup"}
        swap(res, token, {**owed, "token": token, "owed": True, "restore": True})
        print(f"lease: {res} could not be restored (`{what}` failed); it is owed. The next `at lease take` retries, or "
              f"the owner restores it, then `at lease clear {res} --restored`", file=sys.stderr)
    return ok


def hold_record(entry: dict, task, reason, ttl: float, restore: bool) -> dict:
    """The record of a `take` of a service or host entry: it lives past this call, for <task>."""
    top, main_top = checkouts()
    pid = int(os.environ.get("CLAUDE_PID") or 0)  # without it the parent is a shell that dies with this call
    now = time.time()
    return {"service": True, "token": os.urandom(8).hex(), "root": repo_of(entry["root"]), "session": session_id() or None, "pid": pid, "pid_start": start_time(pid) if pid else None,
            "task": task, "reason": reason, "start": now, "claimed": now, "ttl": ttl, "checkout": top, "repo": main_top,
            "url": entry.get("url"), "restore": bool(restore or entry.get("restore") or entry.get("stop"))}


def start_server(res: str, entry: dict, rec: dict) -> int:
    """`serve` in its own process group, recorded in the lease; 3 and no lease when it fails at once."""
    log = lease_dir() / f"{res}.serve.log"
    # the trailing `exit` keeps sh from exec'ing (the command line stays) and keeps the command's status
    argv = ["sh", "-c", entry["serve"] + "\nexit $?"]
    with os.fdopen(os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out:
        os.fchmod(out.fileno(), 0o600)
        proc = subprocess.Popen(argv, cwd=entry["root"], stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                start_new_session=True)
    rec["served"] = {"pid": proc.pid, "start": start_time(proc.pid), "argv": argv}
    if not swap(res, rec["token"], rec):
        end_served(rec["served"])
        print(f"lease take: {res} changed hands before `serve` was recorded; the server is stopped", file=sys.stderr)
        return 3
    try:
        code = proc.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        code = 0
    if code:
        swap(res, rec["token"], None)
        # not signalled: `end_served` needs the running `serve` shell, which has exited; a background child may remain
        left = f"; processes of group {proc.pid} may still run" if group_alive(proc.pid) else ""
        print(f"lease take: `serve` of {res} exited {code}; no lease taken, see {log}{left}", file=sys.stderr)
        return 3
    return 0


def span(secs: float) -> str:
    m = int(max(0, secs)) // 60
    return f"{m} min" if m < 120 else f"{m // 60} h"


def healthy(entry: dict) -> str:
    check = entry["health"]
    if check.startswith(("http://", "https://")):
        try:
            with urllib.request.urlopen(check, timeout=5):
                return "ok"
        except (OSError, ValueError, http.client.HTTPException):
            return "fail"
    try:
        p = subprocess.run(["sh", "-c", check], cwd=entry["root"], stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "fail"
    return "ok" if p.returncode == 0 else "fail"


def held() -> list:
    """(resource, record) of every live lease, without taking the lock or removing a file (read-only views)."""
    out = []
    for p in sorted(lease_dir().glob("*.json")):
        try:
            rec = sane(json.loads(p.read_text()))
            if state_of(rec) != "free":
                out.append((p.stem, rec))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def clear(res: str, restored: bool) -> int:
    if (session_id() or os.environ.get("AT_TASK_ROLE")) and os.environ.get("AGENTS_LEASE_OWNER") != "1":
        print("lease clear: refused inside a session; the owner runs it in their own shell", file=sys.stderr)
        return 3
    with locked() as d:
        rec, st = read(d, res)
        if rec is None:
            return 0
        if st == "held":
            print(f"lease: {res} is still held, nothing to clear. " + describe(res, rec), file=sys.stderr)
            return 3
        if st == "owed" and not restored:
            print(f"lease: {res} is owed; the resource must be restored first, then `at lease clear {res} --restored`", file=sys.stderr)
            return 3
        (d / f"{res}.json").unlink(missing_ok=True)
    return 0


def list_all(as_json: bool) -> int:
    rows = []
    with locked() as d:
        for p in sorted(d.glob("*.json")):
            rec, st = read(d, p.stem)
            if rec:
                rows.append({"resource": p.stem, "state": st, **rec, "waiting": waiters(d, p.stem)})
    if as_json:
        print(json.dumps(rows))
    for r in rows:
        if not as_json:
            print(describe(r["resource"], r) + queue_text(r["waiting"]))
    return 0


def run(res: str, ttl: float, cmd: list, task=None, wait: float = 0) -> int:
    code = take(res, ttl, task=task, own_pid=True, wait=wait)
    if code:
        return code
    child = []
    for sig in (signal.SIGTERM, signal.SIGHUP):  # forward to the command; the finally below still releases
        signal.signal(sig, lambda n, _f: child and child[0].send_signal(n))
    try:
        child.append(subprocess.Popen(cmd))
        rc = child[0].wait()
        return rc if rc >= 0 else 128 - rc
    except OSError as e:
        print(f"lease run: {e}", file=sys.stderr)
        return 127
    finally:
        release(res, own_pid=True)


# The default `suite` resource: full test suites and heavy builds, one holder at a time per host (parallel suites
# OOM-killed each other, exit 137). It is a wrap resource: the guard refuses a matching command that does not run
# through `at lease run suite --wait 60 -- <command>` (that lease lives exactly as long as the command). The patterns
# read one shell segment at a time, after quoted text and heredoc bodies are cut out and the command prefixes
# (env assignments, `time`, `timeout N`, `sudo`, `uv run`, `npx`, `python -m`, a directory path) are removed, so they
# start with `^`. A scoped run (a path or test file, `-k`, `-m`, `::node`, `-t`, `--filter`, `--tests`, `-Dtest=`,
# `-p` for cargo and mvn) does not match; a bare directory (`pytest tests`, `pytest .`) is the whole suite.
# simplicity: a selector inside a shell variable or `bash -c "..."` is not seen; revisit when a scoped run is
# refused (or a full one missed) in practice.
_SEG = r".*"
_SCOPED = (r"(?!.*(?:\s-(?:k|m|t|o|run)(?:[\s=]|$)|\s[\w.][^\s=:]*[/.][^\s=:]*::|\s[^\s-][^\s]*\.(?:py|[jt]sx?|mjs|cjs|rs|go|java|kt)\b"
           r"|\s[\w.][^\s=]*/|--(?:testPathPattern|testNamePattern|onlyChanged|changedSince|findRelatedTests|filter|grep|tests|package)\b"
           r"|\s-Dtest=|\s-F\s))")
_SCOPED_P = _SCOPED[:-2] + r"|\s-p\s))"  # cargo and mvn: `-p` names a package; for pytest it is a plugin
_BARE = r"(?:\s+--?[\w=.%-]*(?:\s+[\d.%]+)?)*\s*$"  # only flags follow: no selector
DEFAULT_SUITE = {
    "what": "full test suites and heavy builds (run as `at lease run suite --wait 60 -- CMD`; cap workers, e.g. `-n 4`, `--maxWorkers=50%`)",
    "idle_minutes": 60,
    "wrap": True,
    "match": [
        r"^pytest(?![\w-])" + _SCOPED,
        r"^(?:npm|pnpm|yarn|bun)(?:\s+(?:-r|--recursive|-w|--workspaces))*\s+(?:run\s+)?test(?![\w-])" + _SCOPED,
        r"^(?:jest|vitest)(?![\w-])(?:\s+run)?" + _SCOPED + _BARE,
        r"^go\s+test(?!.*\s-(?:test\.)?run[\s=])" + _SEG + r"(?<=\s)\./\.\.\.(?:\s|$)",
        r"^cargo\s+test(?![\w-])" + _SCOPED_P + _BARE,
        r"^make\s+(?:-\S+\s+(?:\d+\s+)?)*(?:test|tests|check)(?![\w/.:-])(?!.*\s\w+=)",
        r"^gradlew?\s+(?:\S+\s+)*?test(?![\w-])" + _SCOPED,
        r"^mvnw?\s+(?:\S+\s+)*?test(?![\w-])" + _SCOPED_P,
        r"^at\s+check(?![\w-])(?!.*--(?:skip-commands|install-hook|uninstall-hook|print-hook))",  # the repo's whole check list
        # heavy builds
        r"^(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?build(?![\w-])",
        r"^docker\s+(?:buildx\s+|compose\s+)?build(?![\w-])",
        r"^cargo\s+build(?![\w-])" + _SCOPED_P,
        r"^gradlew?\s+(?:\S+\s+)*?(?:build|assemble)(?![\w-])" + _SCOPED,
        r"^mvnw?\s+(?:\S+\s+)*?(?:package|install)(?![\w-])" + _SCOPED_P,
    ],
}
# Unbounded worker counts, refused (also inside `at lease run suite -- ...`) while the default `suite` is in force.
UNCAPPED = re.compile(r"\s-n\s*(?:auto|logical)\b|--numprocesses[= ]\s*(?:auto|logical)\b"
                      r"|(?:\s-w\s*|--maxWorkers[= ]\s*)(?:100%|auto)(?![\w%])")

_HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2)([^\n]*)\n.*?\n[ \t]*\3[ \t]*(?=\n|$)", re.S)
_QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
_REDIRECT = re.compile(r"\d*>&\d+|&>>?\S*|\d*>>?\s*[^\s;&|]+|\s<\s*[^\s;&|]+")
_PREFIX = re.compile(
    r"\s*(?:\w+=\S*"
    r"|(?:sudo|env|nice|nohup|time|command|exec)(?=\s)(?:\s+-{1,2}[\w-]+(?:[= ]\d+)?)*"
    r"|timeout(?:\s+-[ks]\s*\S+|\s+--\S+)*\s+\d\S*"
    r"|(?:uv|poetry|pipenv|pdm|hatch)\s+run(?=\s)"
    r"|(?:npx|bunx)(?:\s+(?:-y|--yes|--no-install))*"
    r"|(?:pnpm|yarn)\s+(?:exec|dlx)(?=\s)"
    r"|python[\d.]*\s+-m(?=\s))\s+")
_PYTEST_OPTS = re.compile(r"\s(?:-[pncoW]|--(?:rootdir|confcutdir|basetemp|junitxml|junit-xml|maxfail|durations|cov|cov-report|dist"
                          r"|tb|color|log-level|numprocesses|ignore|deselect))\s+\S+|\s(?:\./?|tests?/?|\./tests?/?)(?=\s|$)")


def _unquote(m) -> str:
    """A quoted word stays (`--numprocesses="auto"` is still capped); any other quoted text becomes one inert path-like word."""
    body = m.group(0)[1:-1]
    return body if re.fullmatch(r"[\w./%:=@+-]+", body) else "x/x"


def _segments(cmd: str) -> list:
    """The shell segments of `cmd` with quoted text, heredoc bodies and command prefixes removed."""
    s = _HEREDOC.sub(lambda m: m.group(1) + m.group(4), cmd)
    s = _REDIRECT.sub(" ", _QUOTED.sub(_unquote, s))
    out = []
    for part in re.split(r"[;&|\n()`]", s):
        part = part.strip()
        while part:
            m = _PREFIX.match(part) or re.match(r"\S*/(?=\S)", part)  # a prefix word, or the directory of the program
            if not m:
                break
            part = part[m.end():].lstrip()
        if part:
            out.append(part)
    return out


def _match_view(seg: str) -> str:
    """pytest's value-taking flags (`-p x`, `--rootdir src/`) and a bare root directory are not selectors."""
    return _PYTEST_OPTS.sub("", seg) if re.match(r"(?:py\.test|pytest)(?![\w-])", seg) else seg


def _lease_inner(cmd: str, name: str) -> list:
    """Segments of the command a `at lease run <name> ... -- CMD` wraps (a `sh -c SCRIPT` is opened); [] when none."""
    try:
        lx = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lx.whitespace_split = True
        toks = list(lx)
    except ValueError:
        return []
    out = []
    for i, t in enumerate(toks):
        if t.rsplit("/", 1)[-1] == "at" and toks[i + 1:i + 4] == ["lease", "run", name] and "--" in toks[i:]:
            inner = []
            for u in toks[toks.index("--", i) + 1:]:
                if u in (";", "&&", "||", "|", "&", "|&", "(", ")"):
                    break
                inner.append(u)
            if len(inner) >= 3 and inner[0].rsplit("/", 1)[-1] in ("sh", "bash", "zsh", "dash") and re.fullmatch(r"-[a-z]*c[a-z]*", inner[1]):
                inner = [inner[2]]
            out += _segments(" ".join(inner))
    return out


_WRAPPER = re.compile(r"at\s+(?:lease\s+(?:run|take)\s+([a-z0-9][a-z0-9-]*)|job\s+run)(?=\s)(?:.*?\s)?--\s+(.*)$")


def _views(segs: list, leased: frozenset = frozenset()) -> list:
    """(segment, names of the leases it runs inside) for each command, opening `at lease run|take NAME ... -- CMD` and
    `at job run ... -- CMD`: a lease covers only the command it wraps, not the next one after a `;`."""
    out = []
    for seg in segs:
        m = _WRAPPER.match(seg)
        if m:
            out += _views(_segments(m.group(2)), leased | ({m.group(1)} if m.group(1) else frozenset()))
            continue
        t = re.match(r"at\s+lease\s+take\s+([a-z0-9][a-z0-9-]*)(?=\s|$)", seg)
        if t:  # `at lease take NAME ... && CMD`: the session holds NAME for the commands after it
            leased = leased | {t.group(1)}
        out.append((seg, leased))
    return out


def _wrap_command(cmd: str, segs: list) -> str:
    """`cmd` as the argument list after `at lease run suite --wait 60 --`."""
    c = cmd.strip()
    simple = len(segs) == 1 and re.fullmatch(r"[\w./-]+[^;&|\n()`<>$]*", c)
    if simple:
        return ("env " + c) if re.match(r"\w+=", c) else c  # `X=1 cmd` is not a program name for `at lease run`
    return "bash -c " + shlex.quote(c)


def resource_files(cwd: str) -> list:
    """The host list, then the nearest `.agents/resources.json` at or above cwd (it wins on a shared name)."""
    conf = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    files = [Path(conf) / "agents-template" / "resources.json"]
    d = Path(cwd or ".").resolve()
    for up in (d, *d.parents):
        if (up / ".agents" / "resources.json").is_file():
            files.append(up / ".agents" / "resources.json")
            break
    return [f for f in files if f.is_file()]


def service_field_problem(e: dict) -> str:
    """Why a service or host field is unusable; "" when none is."""
    for k in ("serve", "stop", "health", "url"):
        if e.get(k) is not None and not (isinstance(e[k], str) and e[k].strip()):
            return f"`{k}` must be a non-empty string"
    hours, port = e.get("max_hours", 24), e.get("port")
    if isinstance(hours, bool) or not isinstance(hours, (int, float)) or not (math.isfinite(hours) and hours > 0):
        return "`max_hours` must be a number above 0"
    if port is not None and (isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536):
        return "`port` must be a port number"
    return ""


def resources(cwd: str):
    """({name: {"what", "match": [compiled], "idle_minutes"}}, [error, ...]); a bad entry is an error, not a resource."""
    out, errors = {"suite": {"what": DEFAULT_SUITE["what"], "match": [re.compile(x) for x in DEFAULT_SUITE["match"]],
                             "idle_minutes": DEFAULT_SUITE["idle_minutes"], "restore": None, "restore_timeout": 10,
                             "root": str(Path.home()), "builtin": True, "wrap": True}}, []
    for f in resource_files(cwd):
        try:
            data = json.loads(f.read_text())
        except (OSError, ValueError) as e:
            errors.append(f"{f}: {e}")
            continue
        if not isinstance(data, dict):
            errors.append(f"{f}: the top level must be an object of resources")
            continue
        for name, e in data.items():
            if e is None:  # `"suite": null` turns a default off
                out.pop(name, None)
                continue
            kind = e.get("kind") if isinstance(e, dict) else None
            long_lived = kind in ("service", "host")
            pats = e.get("match", [] if long_lived else None) if isinstance(e, dict) else None
            idle = e.get("idle_minutes", 15) if isinstance(e, dict) else None
            wrap = e.get("wrap", False) if isinstance(e, dict) else False
            if not NAME.match(str(name)):
                errors.append(f"{f}: {name!r}: the name must match [a-z0-9][a-z0-9-]*")
            elif kind is not None and not long_lived:
                errors.append(f"{f}: {name}: `kind` must be service or host")
            elif not (isinstance(pats, list) and (pats or long_lived) and all(isinstance(x, str) and x for x in pats)):
                errors.append(f"{f}: {name}: `match` must be a list of regular expressions")
            elif bad := service_field_problem(e):
                errors.append(f"{f}: {name}: {bad}")
            elif isinstance(idle, bool) or not isinstance(idle, (int, float)) or not (math.isfinite(idle) and idle > 0):
                errors.append(f"{f}: {name}: `idle_minutes` must be a number above 0")
            elif not isinstance(wrap, bool):
                errors.append(f"{f}: {name}: `wrap` must be true or false")
            else:
                try:
                    rt = e.get("restore_timeout_minutes", 10)
                    if e.get("restore") is not None and not (isinstance(e["restore"], str) and e["restore"].strip()):
                        errors.append(f"{f}: {name}: `restore` must be a command line")
                    elif isinstance(rt, bool) or not isinstance(rt, (int, float)) or not (math.isfinite(rt) and rt > 0):
                        errors.append(f"{f}: {name}: `restore_timeout_minutes` must be a number above 0")
                    else:
                        out[name] = {**{k: e.get(k) for k in ("serve", "stop", "health", "url", "port")},
                                     "kind": kind, "max_hours": e.get("max_hours", 24),
                                     "what": str(e.get("what") or ""), "match": [re.compile(x) for x in pats], "idle_minutes": idle,
                                     "restore": e.get("restore"), "restore_timeout": rt, "wrap": wrap,
                                     "root": str(f.parent.parent if f.parent.name == ".agents" else Path.home())}
                except re.error as err:
                    errors.append(f"{f}: {name}: bad pattern: {err}")
    return out, errors


def _lock_wait() -> float:
    try:
        return max(0.1, float(os.environ.get("AGENTS_LEASE_LOCK_WAIT", "8")))
    except ValueError:
        return 8.0


def _wrap_refusal(name: str, cmd: str, segs: list, at: str = "") -> str:
    if at and re.search(r"(?:^|[;&|(]\s*)at\s+(?:job|lease)\s+run\b", cmd):
        return (f"{name}: `{at}` uses a resource that one holder at a time may use. Put `at lease run {name} --wait 60 --` "
                f"directly before it (inside `at job run ... --` when you use one), so the lease is held exactly while it "
                f"runs and queues first come first served.")
    c = _wrap_command(cmd, segs)
    return (f"{name}: this command uses a resource that one holder at a time may use. Run it through the lease, which "
            f"queues first come first served and is held exactly while the command runs: `at lease run {name} --wait 60 -- {c}`. "
            f"To keep working meanwhile: `at job run --name {name}-lease -- at lease run {name} --wait 60 -- {c}`, "
            f"then `at job wait {name}-lease`.")


def _holds(name: str, session: str) -> bool:
    """True when `session` holds `name` (an `at lease take`); a busy table reads as not held (the refusal stays)."""
    try:
        with locked(wait=_lock_wait()) as d:
            rec, st = read(d, name)
    except LockBusy:
        return False
    return bool(rec) and rec.get("session") == session and st in ("held", "overdue")


def guard(payload: dict) -> int:
    """PreToolUse check of one shell command: 0 lets it run, 3 refuses it (the text on stderr goes to the agent)."""
    cmd = (payload.get("tool_input") or {}).get("command")
    session = "".join(c for c in str(payload.get("session_id") or "") if c.isalnum() or c in "._-")
    if not isinstance(cmd, str) or not session:
        return 0
    res, _errors = resources(str(payload.get("cwd") or "."))
    refused = []
    segs = _segments(cmd)
    for name, e in res.items():
        if e.get("builtin"):
            # the default suite: patterns read the cleaned segments; a match must run through `at lease run|take`
            views = [(x, ls) for x, ls in _views(segs) if any(p.search(_match_view(x)) for p in e["match"])]
            inner = [x for x in _lease_inner(cmd, name) if any(p.search(_match_view(x)) for p in e["match"])]
            bare = [x for x, ls in views if name not in ls]
            if any(UNCAPPED.search(x) for x in [x for x, _ls in views] + inner):
                refused.append(f"{name}: full suites and heavy builds share this host's memory; cap the workers "
                               "(`pytest -n 4`, `jest --maxWorkers=50%`) instead of `auto`/100%. Declare `suite` in "
                               ".agents/resources.json to allow more.")
            elif bare and not _holds(name, session):
                refused.append(_wrap_refusal(name, cmd, segs, bare[0]))
            continue
        if not any(p.search(cmd) for p in e["match"]):
            continue
        if re.search(rf"(^|[^\w.-])at\s+lease\s+(run|take)\s+{name}(\s|$)", cmd):
            continue  # the command takes the lease itself
        if e.get("wrap"):
            refused.append(_wrap_refusal(name, cmd, segs))
            continue
        try:
            with locked(wait=_lock_wait()) as d:
                rec, _st = read(d, name)
                q = waiters(d, name)
                now = time.time()
                reason = "auto: " + (cmd.split() or [""])[0]  # the first word only: a command may hold a credential
                if rec and rec.get("session") == session:
                    write(d, name, {**rec, "last_use": now})
                elif rec is None and not q:
                    write(d, name, {"session": session, "pid": os.getpid(), "pid_start": None, "task": None,
                                    "reason": reason, "start": now, "last_use": now,
                                    "ttl": e["idle_minutes"], "restore": False, "auto": True})
                elif rec and not q and not e.get("restore") and stale(rec, _st, e):
                    write(d, name, {"session": session, "pid": os.getpid(), "pid_start": None, "task": None,
                                    "reason": reason, "start": now, "last_use": now,
                                    "ttl": e["idle_minutes"], "restore": False, "auto": True, "took_from": rec.get("session")})
                else:
                    passed = (f"Your lease on {name} was overdue and unused, so it passed to the next session. "
                              if rec and rec.get("took_from") == session else "")
                    refused.append(passed + (describe(name, rec) if rec else f"lease: {name} is free") + queue_text(q)
                                   + f". Queue for it: `at job run --name {name}-lease -- at lease run {name} --wait <minutes> "
                                   f"--ttl <minutes> -- <command>`, then `at job wait {name}-lease`; for several commands "
                                   f"`at lease take {name}{' --for <task>' if e.get('kind') else ''} --ttl <minutes> --wait <minutes>` and `at lease release {name}` after. "
                                   "Do other work meanwhile; never message or stop the holder.")
        except LockBusy as err:
            if refused:
                break  # a refusal already decided stands; only the unchecked rest fails open
            print(f"{err}; the command runs unchecked", file=sys.stderr)  # fail open: a busy table never stops work
            return 0
    for line in refused:
        print(line, file=sys.stderr)
    return 3 if refused else 0


def list_resources(cwd: str, as_json: bool, health: bool = False) -> int:
    res, errors = resources(cwd)
    rows = []
    with locked() as d:
        for name, e in sorted(res.items()):
            rec, st = read(d, name)
            rows.append({"resource": name, "what": e["what"], "state": st, "holder": rec, "waiting": waiters(d, name)})
    for r in rows:  # outside the lock: a health check may take seconds
        e = res[r["resource"]]
        r.update({k: e[k] for k in ("url",) if e.get(k)})
        if e.get("health"):  # a checkout declares the command: it runs only when asked for
            r.update({"health": healthy(e)} if health else {"health_check": e["health"]})
    if as_json:
        print(json.dumps({"resources": rows, "errors": errors}))
    else:
        for r in rows:
            line = describe(r["resource"], r["holder"]) if r["holder"] else f"lease: {r['resource']} is free"
            if r.get("url") and not (r["holder"] or {}).get("url"):
                line += f", {printable(r['url'])}"
            if r.get("health"):
                line += f", health {r['health']}"
            if r.get("health_check"):
                line += f", health check: {printable(r['health_check'])}"
            print(line + queue_text(r["waiting"]) + (f"  [{printable(r['what'])}]" if r["what"] else ""))
    for e in errors:
        print(f"lease resources: {e}", file=sys.stderr)
    return 2 if errors else 0


def ttl_arg(v: str) -> float:
    try:
        f = float(v)
    except ValueError:
        f = math.nan
    if not (math.isfinite(f) and f > 0):
        raise argparse.ArgumentTypeError(f"ttl must be a finite number of minutes above 0, not {v!r}")
    return f


def main(argv: list) -> int:
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="at lease")
    sub = ap.add_subparsers(dest="verb", required=True)
    t = sub.add_parser("take")
    t.add_argument("--ttl", type=ttl_arg, help="minutes; a declared service or host defaults to its max_hours")
    t.add_argument("--serve", action="store_true", help="start the service's `serve` command and record its process")
    t.add_argument("--for", dest="task")
    t.add_argument("--reason")
    t.add_argument("--restore", action="store_true")
    r = sub.add_parser("run", help="take, run the command after --, release; exit 3 with 'lease: <resource> is held' "
                       "on stderr means refused before the command ran")
    r.add_argument("--ttl", type=ttl_arg, default=30)
    r.add_argument("--for", dest="task")
    for p in (t, r):
        p.add_argument("--wait", type=ttl_arg, default=0, metavar="MIN",
                       help="queue for a held resource for up to MIN minutes (first come first served) instead of exit 3")
    c = sub.add_parser("clear")
    c.add_argument("--restored", action="store_true")
    ls = sub.add_parser("list")
    ls.add_argument("--json", action="store_true")
    sub.add_parser("guard", help="hook use: read a PreToolUse payload on stdin; exit 3 refuses the command")
    rs = sub.add_parser("resources", help="the declared resources (.agents/resources.json and the host list) with holder and queue")
    rs.add_argument("--json", action="store_true")
    rs.add_argument("--health", action="store_true", help="run each declared health check")
    for p in (t, r, c, sub.add_parser("release")):
        p.add_argument("resource")
    a = ap.parse_args(argv)
    if a.verb == "guard":
        try:
            return guard(json.loads(sys.stdin.read()))
        except (ValueError, AttributeError, OSError):
            return 0  # an unreadable payload never refuses a command
    if a.verb == "resources":
        return list_resources(os.getcwd(), a.json, a.health)
    if a.verb != "list" and not NAME.match(a.resource):
        ap.error("resource must match [a-z0-9][a-z0-9-]*")
    if a.verb == "run" and not cmd:
        ap.error("run needs a command after --")
    if a.verb != "run" and cmd:
        ap.error("unexpected --")
    if a.verb == "take":
        return take(a.resource, a.ttl, a.task, a.reason, a.restore, wait=a.wait, serve=a.serve)
    if a.verb == "run":
        return run(a.resource, a.ttl, cmd, a.task, a.wait)
    if a.verb == "release":
        return release(a.resource)
    if a.verb == "clear":
        return clear(a.resource, a.restored)
    return list_all(a.json)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
