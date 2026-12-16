"""`at job` and `at wait`: blocking waits, so an agent never polls a long command.

`at job run --name N [--wait] -- CMD` starts CMD detached in a job directory (meta.json, log, rc) under
$AGENTS_JOB_DIR or ~/.local/state/agents-template/jobs/<repo-hash>/N. `at job wait N` and `at wait --file F
--match RE` block until the job ends or a line matches. Default timeout (`default_timeout`): AGENTS_JOB_WAIT_TIMEOUT,
else 170 s in a Claude Code session, whose Bash tool moves a call to the background after 180 s, else 540 s (a call
is stopped at 600 s). The wait ends first, with exit 124 and the line `still running; wait again: ...`.
`job wait|stop <name>` looks in the current repo's job directory first, then for the one job of that name in any repo.
`at wait --file` reads only inside the job directory and the task run folders, so it cannot read any other file.
Exit codes: 0 ok, 2 usage or path outside the fence, 3 refused (name in use), 124 timeout. stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

from lease import start_time  # lib/lease.py, next to this file

NAME = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
DEFAULT_TIMEOUT = 540.0
CLAUDE_TIMEOUT = 170.0  # under the 180 s after which Claude Code's Bash tool moves a call to the background


def default_timeout() -> float:
    v = os.environ.get("AGENTS_JOB_WAIT_TIMEOUT", "")
    try:
        f = float(v)
        if 0 < f < float("inf"):
            return f
    except ValueError:
        pass
    return CLAUDE_TIMEOUT if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_SESSION_ID") else DEFAULT_TIMEOUT
POLL = 0.2
READ_MAX = 1 << 20  # bytes read per poll
LINE_MAX = 1 << 16  # a line is cut to this before the regex sees it
RUN_FOLDERS = ("docs/tasks_manager/_runs", "docs/_plans/_runs")


def repo_root() -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(out.stdout.strip() if out.returncode == 0 else os.getcwd()).resolve()


def jobs_dir() -> Path:
    d = os.environ.get("AGENTS_JOB_DIR")
    if d:
        return Path(d).resolve()
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    # resolved like every path the fence compares against, so a symlinked state dir keeps its own logs readable
    return (Path(state) / "agents-template" / "jobs" / hashlib.sha1(str(repo_root()).encode()).hexdigest()[:12]).resolve()


def find(name: str) -> Path:
    """The job directory of `name`: the current repo's, else the only one of that name under another repo (a job
    started from a sibling checkout); the current repo's path when there is none or more than one."""
    d = jobs_dir() / name
    if (d / "meta.json").exists() or os.environ.get("AGENTS_JOB_DIR"):
        return d
    others = sorted(p for p in d.parent.parent.glob(f"*/{name}") if (p / "meta.json").exists())
    if len(others) == 1:
        return others[0]
    if others:
        repos = ", ".join(str((read_meta(p) or {}).get("repo") or p.parent.name) for p in others)
        print(f"job: {len(others)} jobs named {name} in other repos ({repos}): run the wait from the job's repo", file=sys.stderr)
    return d


def alive(pid, start=None) -> bool:
    """Running: not gone, not a zombie, and (when /proc gave a start time) not a reused pid."""
    if not isinstance(pid, int):
        return False
    try:
        os.kill(pid, 0)
    except PermissionError:
        pass
    except OSError:
        return False
    if not Path("/proc/self/stat").exists():  # no /proc: kill(0) alone decided
        return True
    if start is not None and start_time(pid) != start:
        return False
    try:
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except (OSError, IndexError):
        return False  # /proc exists, so a missing entry means the process is gone


def read_meta(d: Path):
    try:
        return json.loads((d / "meta.json").read_text())
    except (OSError, ValueError):
        return None


def read_rc(d: Path):
    try:
        return int((d / "rc").read_text().strip())
    except (OSError, ValueError):
        return None


def tail(path: Path, n: int = 15) -> list:
    try:
        return path.read_text(errors="replace").splitlines()[-n:]
    except OSError:
        return []


def timeout_arg(v: str) -> float:
    try:
        f = float(v)
    except ValueError:
        f = -1.0
    if not 0 <= f < float("inf"):
        raise argparse.ArgumentTypeError(f"timeout must be a number of seconds, 0 or more, not {v!r}")
    return f


@contextlib.contextmanager
def locked(d: Path, exclusive: bool):
    """flock on <job>/.lock: `run` holds it exclusively while it resets the job; readers share it for one look."""
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ".lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield


def snapshot(d: Path):
    """(meta, rc, running) read together, so a re-run in progress never looks like a dead job."""
    if not (d / "meta.json").exists():
        return None, None, False
    with locked(d, False):
        meta = read_meta(d)
        rc = read_rc(d)
        running = bool(meta) and rc is None and alive(meta.get("pid"), meta.get("start"))
        if not running and rc is None:
            rc = read_rc(d)  # the job may have written rc and exited between the two reads
        return meta, rc, running and rc is None


def job_run(name: str, cmd: list, wait: bool, timeout: float) -> int:
    d = jobs_dir() / name
    with locked(d, True):
        old = read_meta(d)
        if old and read_rc(d) is None and alive(old.get("pid"), old.get("start")):
            print(f"job: {name} is still running (pid {old['pid']})", file=sys.stderr)
            return 3
        for f in ("rc", "rc.tmp", "log"):
            (d / f).unlink(missing_ok=True)
        # The wrapper writes rc last and atomically, so a reader never sees a partial code.
        script = 'sh -c "$1"; echo $? > "$2/rc.tmp"; mv "$2/rc.tmp" "$2/rc"'
        with open(d / "log", "wb") as log:
            p = subprocess.Popen(["sh", "-c", script, "job", shlex.join(cmd), str(d)], stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        meta = {"name": name, "pid": p.pid, "start": start_time(p.pid), "cmd": cmd, "started": time.time(),
                "repo": str(repo_root())}
        (d / "meta.tmp").write_text(json.dumps(meta))
        os.replace(d / "meta.tmp", d / "meta.json")
    print(f"job {name} pid {p.pid} log {d / 'log'}")
    sys.stdout.flush()
    return job_wait(name, timeout, proc=p) if wait else 0


def job_wait(name: str, timeout: float, proc=None) -> int:
    d = jobs_dir() / name if proc is not None else find(name)
    end = time.monotonic() + timeout
    while True:
        meta, rc, running = snapshot(d)
        if not meta:
            print(f"job: no job named {name}", file=sys.stderr)
            return 2
        if rc is not None:
            break
        if not running:
            print(f"job {name} ended without an exit code (stopped or killed); log {d / 'log'}")
            return 143
        if time.monotonic() >= end:
            print(f"still running; wait again: at job wait {name}")
            return 124
        if proc is not None:
            proc.poll()  # reap the wrapper so alive() does not see a zombie as running
        time.sleep(POLL)
    secs = max(0.0, (d / "rc").stat().st_mtime - meta.get("started", 0))
    print(f"job {name} rc={rc} {secs:.0f}s log {d / 'log'}")
    for line in tail(d / "log"):
        print(line)
    return rc


def age(secs: float) -> str:
    secs = int(max(0, secs))
    return f"{secs}s" if secs < 120 else f"{secs // 60}m" if secs < 7200 else f"{secs // 3600}h"


def job_list() -> int:
    for d in sorted(p for p in jobs_dir().glob("*") if p.is_dir()):
        meta = read_meta(d)
        if not meta:
            continue
        rc = read_rc(d)
        state = f"rc={rc}" if rc is not None else "running" if alive(meta.get("pid"), meta.get("start")) else "dead"
        print(f"{d.name}\t{state}\tage {age(time.time() - meta.get('started', 0))}\tpid {meta.get('pid')}")
    return 0


def job_stop(name: str) -> int:
    d = find(name)
    meta, rc, running = snapshot(d)
    if not meta:
        print(f"job: no job named {name}", file=sys.stderr)
        return 2
    if not running:  # includes a pid that now belongs to another process: never signal it
        print(f"job {name} is not running")
        return 0
    try:
        os.killpg(meta["pid"], signal.SIGTERM)  # own session: the group is the wrapper and its command
    except OSError as e:
        print(f"job: stop {name}: {e}", file=sys.stderr)
        return 1
    print(f"job {name} stopped")
    return 0


def fenced(path: Path) -> bool:
    roots = [jobs_dir()] + [(repo_root() / r).resolve() for r in RUN_FOLDERS]
    return any(path == r or r in path.parents for r in roots)


def wait_file(file: str, match, fail, timeout: float | None) -> int:
    timeout = default_timeout() if timeout is None else timeout
    path = Path(file).resolve()  # resolves symlinks and `..` before the fence check
    if not fenced(path):
        print(f"wait: {file} is outside the job directory and the task run folders", file=sys.stderr)
        return 2

    def verdict(raw: bytes):
        line = raw[:LINE_MAX].decode(errors="replace")
        if fail and fail.search(line):
            return 1, f"wait: fail line: {line}"
        if match.search(line):
            return 0, f"wait: matched: {line}"

    end = time.monotonic() + timeout
    ident, offset, partial, checked = None, 0, b"", b""
    while True:
        chunk = b""
        try:
            with open(path, "rb") as f:
                st = os.fstat(f.fileno())  # the open handle, so a replacement between stat and read cannot mislead
                if (st.st_dev, st.st_ino) != ident or st.st_size < offset:
                    ident, offset, partial, checked = (st.st_dev, st.st_ino), 0, b"", b""  # replaced or truncated
                f.seek(offset)
                chunk = f.read(READ_MAX)
                offset += len(chunk)
        except OSError:
            pass  # not there yet: keep waiting
        lines = (partial + chunk).split(b"\n")
        partial = lines.pop()[:LINE_MAX]
        for raw in lines:
            hit = verdict(raw)
            if hit:
                print(hit[1])
                return hit[0]
        if not chunk and partial and partial != checked:  # quiet for one poll: a last line with no newline counts
            checked = partial
            hit = verdict(partial)
            if hit:
                print(hit[1])
                return hit[0]
        if len(chunk) == READ_MAX:
            continue  # more is waiting: read it before the timeout or the sleep
        if time.monotonic() >= end:
            again = [file, "--match", match.pattern] + (["--fail", fail.pattern] if fail else [])
            print("still running; wait again: at wait --file " + shlex.join(again))
            return 124
        time.sleep(POLL)


def regex(v: str):
    try:
        return re.compile(v)
    except re.error as e:
        raise argparse.ArgumentTypeError(f"bad regex {v!r}: {e}")


def add_wait_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--file", required=True)
    ap.add_argument("--match", type=regex, required=True, help="Python regex, caller-supplied; each line is cut to 64 KiB")
    ap.add_argument("--fail", type=regex, help="Python regex, caller-supplied: a matching line exits 1")
    ap.add_argument("--timeout", type=timeout_arg, default=None)


def main(argv: list) -> int:
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="at job")
    sub = ap.add_subparsers(dest="verb", required=True)
    r = sub.add_parser("run", help="start CMD (after --) detached; --wait blocks like `job wait`")
    r.add_argument("--name", required=True)
    r.add_argument("--wait", action="store_true")
    r.add_argument("--timeout", type=timeout_arg, default=None)
    w = sub.add_parser("wait", help="block until the job ends; exit 124 and `still running; wait again: ...` on timeout")
    w.add_argument("name")
    w.add_argument("--timeout", type=timeout_arg, default=None)
    sub.add_parser("list")
    sub.add_parser("stop").add_argument("name")
    a = ap.parse_args(argv)
    name = getattr(a, "name", None)
    if name is not None and not NAME.match(name):
        ap.error("name must match [a-z0-9][a-z0-9-]*")
    if a.verb == "run" and not cmd:
        ap.error("run needs a command after --")
    if a.verb != "run" and cmd:
        ap.error("unexpected --")
    timeout = default_timeout() if getattr(a, "timeout", None) is None else a.timeout
    if a.verb == "run":
        return job_run(a.name, cmd, a.wait, timeout)
    if a.verb == "wait":
        return job_wait(a.name, timeout)
    if a.verb == "stop":
        return job_stop(a.name)
    return job_list()
