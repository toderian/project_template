"""`at sup watch`: the detached watcher of one supervisor profile. No LLM in it.

  at sup watch start [--interval S] [--no-tick]   fork a detached watcher; refused while one is alive (exit 3)
  at sup watch stop | status                      status exits 0 when running, 3 when not
  at sup watch once [--no-tick]                   one pass in the foreground; prints the actions taken

Files in the profile directory: watch.pid ("<pid> <start time>"), watch.log, watch.json (what was already
emitted, so each notice is sent once), tick.pid (written by the running tick only; the watcher reads it, and emits
`tick_failed` when a tick exits non-zero). `watch start` and `watch stop` are chat-only (sup_ask.require_chat). One pass is `step(profile, hub)`, in order:
limits (a `running` worker stopped by the account's usage limit is `limited` until the reset, then woken; a bg worker
silent for config `stall_minutes`, default 30, is `stalled` and woken once; ticks wait while the account is limited), liveness, reap (stop bg sessions of the profile that sup does not track: sup_workers.reap), leases, answers, free resources, starts, landing, notices,
stale (close notices that went stale), owner (tell the owner when every live worker waits on them),
chat expiry (an `at notify` an hour before the profile's chat token expires), budget (config `token_budget_per_task`,
default 5M, 0 = off: one inbox note to stop and one `at notify` when a task's spend over all its sessions passes it; both budget notes also go to notes/<TASK>, which
hooks/sup-note.sh shows the busy worker after its next Bash call, and neither is an answer that wakes a parked worker), context (config `context_budget`, default
150000 tokens, 0 = off: one inbox note per session to finish the phase, hand off in state.md and end on `Run: HANDOFF`),
ask busy (config `ask_busy_minutes`, default 30, 0 = off: a running worker with an open non-blocking question that old
and no event of its task since gets one owner notice per question, source `watcher`, and is not woken), tick.
Handoffs run before the answers: a `stopped (status HANDOFF)` starts a fresh session of the task in its worktree
(`start-worker --handoff`) and emits `restarted (handoff)`; it is no death (no DEAD_RESTARTS count); past config
`max_handoffs` (default 5) per task it becomes `stopped (status GAVE_UP)` for the owner. Every change of supervisor state takes
`sup_state.locked` briefly; external programs (`at`, `sup_workers`) run outside it, because they lock themselves.
Policy: a `waiting` worker whose bg session is gone is parked (no restart, no `dead`) until its answer wakes it; a dead (running) worker is woken with a restart text up to sup_workers.DEAD_RESTARTS times before `dead` is final; a bad
`claude agents` answer never declares anyone dead; paused and closed packs get no start, wake or landing; an owner-stopped
row is never woken; every `wake failed` line in watch.log carries the reason (sup_workers.WAKE_SAID); a refused start is retried only when the owner touches or the pack or task file changes (a start that
failed inside `claude` also after 5, then 15 minutes), a bg start refused as "… not trusted" (the workspace, or a
folder given with `--add-dir`) switches config
`worker_mode` to headless and retries at once; a dead session whose task is archived on its branch is `done` (inferred), and a final-dead one is landed only once its task is closed out and it waits on nothing; a
landed task's row is settled to `done` and its watcher queue entries closed; a refused landing only
when task/<ID> has a new tip, the owner touches or the hub's `git status --porcelain` changes; before the starts, a pack
repo whose branch was reset off its recorded tip takes the branch head as tip when its pack worktree is clean and no task
holds it (sup_workers.repair_tips), so a landing never leaves a stale tip to the next task; `watch start` warns about a dirty hub; `dead`, `start_refused`, `land_refused`, `owed`, `overdue`,
`ticks_paused`, `limited` (once per reset) and a BLOCKED or GAVE_UP stop add a non-blocking queue entry (source `watcher`) and run `at notify`.
Repeated landings refused for the same reason share their task's open notice until it closes;
a `dead`, `start_refused`, `land_refused` or BLOCKED/GAVE_UP notice closes itself (`by: sup`, with the reason) once its task
starts, wakes or lands again, and a tick's escalation of an event once that event is handled or moot. A resource that
comes free wakes a worker waiting on it when it is auto or granted (also a queued grant). When every live worker waits
on an answer only the owner gives, one "all packs blocked on you"
notice goes out per set of questions; config key `owner_remind_minutes` (0 or missing: off) repeats a reminder at that
interval while every live worker stays blocked on the owner.
`sup_workers` (is_alive, wake, next_tasks) is imported inside the functions. `at` is $AGENTS_AT_BIN. Every `at`
subprocess runs with cwd = the profile's hub (config key `hub`) and AGENTS_SUPERVISOR set, never with the chat token.
Exit codes: 0 ok, 2 usage, 3 refused. stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

import lease
import sup_state

TICK_TIMEOUT = 600.0
TICK_TRIES = 3
STOP = False
_PASS: dict = {}  # per pass: the `claude agents` rows liveness read, so reap does not call it again


def _at() -> str:
    return os.environ.get("AGENTS_AT_BIN", "at")


def _workers():
    import sup_workers
    return sup_workers


def _log(profile: str, text: str) -> None:
    with open(sup_state.profile_dir(profile) / "watch.log", "a", encoding="utf-8") as fh:
        fh.write(f"{sup_state.now()} {text}\n")


def _memory(profile: str) -> dict:
    return sup_state.read_json(sup_state.profile_dir(profile) / "watch.json", {})


def _remember(profile: str, mem: dict) -> None:
    sup_state.write_json(sup_state.profile_dir(profile) / "watch.json", mem)


def _once(mem: dict, group: str, key: str) -> bool:
    """True the first time `key` is seen in `group`."""
    seen = mem.setdefault(group, [])
    if key in seen:
        return False
    seen.append(key)
    return True


def _emit(profile: str, kind: str, task=None, session=None, **data) -> None:
    with sup_state.locked(profile):
        sup_state.emit(profile, kind, task, session, **data)


def _env(profile: str) -> dict:
    return _workers().clean_env(AGENTS_SUPERVISOR=profile)


def _cwd(profile: str) -> str | None:
    hub = sup_state.config(profile).get("hub")
    return hub if hub and os.path.isdir(hub) else None


def _run_at(profile: str, args: list[str], timeout: float = 300, with_profile: bool = True) -> tuple[int, str]:
    """Run `at <args>` in the hub; returns (exit code, first line of the reason)."""
    try:
        p = subprocess.run([_at(), *args, *(["--profile", profile] if with_profile else [])], capture_output=True, text=True,
                           cwd=_cwd(profile), timeout=timeout, env=_env(profile), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, f"{type(e).__name__}: {e}"
    reason = next((ln.strip() for ln in (p.stderr + p.stdout).splitlines() if ln.strip()), "")
    return p.returncode, reason[:300]


def notify_command(profile: str) -> str:
    """The command `at notify` sends with from the hub: AGENTS_NOTIFY_CMD, else `git config agents.notifyCommand` read
    in the hub; "" when neither is set, and then every notice reaches only the queue and `at sup status`."""
    command = os.environ.get("AGENTS_NOTIFY_CMD", "").strip()
    if command:
        return command
    try:
        p = subprocess.run(["git", "config", "agents.notifyCommand"], capture_output=True, text=True, cwd=_cwd(profile) or None,
                           timeout=10, env=_env(profile), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


NOTIFY_OFF = ("no notify command: owner notices reach only the queue and `at sup status`; set "
              "`git config agents.notifyCommand '<command>'` in the hub, or AGENTS_NOTIFY_CMD")


def notify(profile: str, text: str, acts: list[str] | None = None, label: str | None = None) -> bool:
    """`at notify` with `text`; True when it was sent. With `label`, `acts` records what really happened:
    `notified <label>`, `notify failed <label>`, or `<label> (notify off)` when no command is set, so the log never
    claims a notice that went nowhere."""
    if not notify_command(profile):
        if acts is not None and label:
            acts.append(f"{label} (notify off)")
        return False
    rc, _ = _run_at(profile, ["notify", text], timeout=30, with_profile=False)
    if acts is not None and label:
        acts.append(f"{'notified' if rc == 0 else 'notify failed'} {label}")
    return rc == 0


def _owner_touches(profile: str) -> int:
    """Lines of touch.log that are the owner's; a supervisor-run command writes `sup: ...` and is not counted."""
    try:
        lines = (sup_state.profile_dir(profile) / "touch.log").read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    return sum(1 for ln in lines if not ln.partition("\t")[2].startswith("sup:"))


def _age(stamp: str) -> float:
    return _workers().age(stamp)


def _worker_session() -> bool:
    """True (and says so) in a worker session: these commands are for the supervisor and the owner (an honest-mistake check)."""
    who = sup_state.helper_session()
    if who:
        print(f"at: sup: this command is for the supervisor and the owner, not for {who} session", file=sys.stderr)
        return True
    return False


def _closed_out(profile: str, task: str) -> bool:
    """The task file is archived on task/<ID> (sup_digest.closed_out); any trouble reading it is "no"."""
    hub = _cwd(profile)
    if hub is None or not task or not sup_state.TASK.match(task):
        return False
    try:
        import sup_digest
        return sup_digest.closed_out(Path(hub), task)
    except Exception:
        return False


# ---- the pass --------------------------------------------------------------------------

LIMIT_GRACE = 120.0  # seconds after a usage-limit reset before the limited worker is woken
STALL_MINUTES = 30  # config key `stall_minutes`: a running bg worker silent this long, with no turn or lease, is woken once


def _stamp(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(epoch))


def _agents_rows():
    """The `claude agents` rows of this pass, read once; None when the call failed."""
    if "agents" not in _PASS:
        found = _workers().agents()
        if found is None:
            return None
        _PASS["agents"] = found
    return _PASS["agents"]


def _leased(task: str) -> bool:
    with lease.locked() as d:
        return any((rec := lease.read(d, p.stem)[0]) is not None and rec.get("task") == task for p in sorted(d.glob("*.json")))


def _wake_running(profile: str, row: dict, text: str, reason: str, acts: list[str], **fields) -> bool:
    """Wake a `running` row (stop and resume) with `text`; on success set `fields` and emit `restarted` with `reason`."""
    w, task, session = _workers(), row["task"], row["session"]
    ok = w.wake(profile, session, text)
    if not ok:
        acts.append(f"wake failed {task}: {w.WAKE_SAID[-1] if w.WAKE_SAID else 'no reason given'}")
        return False
    with sup_state.locked(profile):
        sup_state.set_worker(profile, session, wake_fail=0, wake_key=None, **({"pid": ok} if type(ok) is int else {}), **fields)
        sup_state.emit(profile, "restarted", task, session, reason=reason)
    _PASS.pop("agents", None)  # read before the stop and resume: liveness must not judge the resumed session by it
    acts.append(f"restarted {task} ({reason})")
    return True


def _limits(profile: str, mem: dict, acts: list[str]) -> None:
    """Runs before liveness, on `running` rows. A worker whose transcript's last assistant message says the account hit its
    usage limit gets `limited` (the reset stamp) and a `limited` event, and is woken LIMIT_GRACE after the reset; liveness
    leaves a limited row alone (a headless one exits at the limit). A bg worker whose transcript has been silent for
    `stall_minutes` (default 30) while `claude agents` shows no turn, its task holds no lease and its transcript shows no
    background command still running (sup_workers.background_jobs) gets `stalled` and one wake per silence.
    simplicity: a background command started before the transcript tail that background_jobs reads is not seen;
    revisit when a stalled wake interrupts one."""
    w = _workers()
    stall = float(sup_state.config(profile).get("stall_minutes", STALL_MINUTES)) * 60
    for row in sup_state.workers(profile):
        task, session = row.get("task"), row.get("session")
        if row.get("state") != "running" or not task or not w._session_ok(session):
            continue
        if row.get("limited"):
            if _age(row["limited"]) < LIMIT_GRACE or w._pack_blocked(profile, task):
                continue
            if not _wake_running(profile, row, w.LIMIT_TEXT.format(task=task), "limit", acts, limited=None):
                key = f"limit:{row['limited']}"
                fails = (row.get("wake_fail", 0) if row.get("wake_key") == key else 0) + 1
                with sup_state.locked(profile):
                    sup_state.set_worker(profile, session, wake_fail=fails, wake_key=key,
                                         **({"limited": None} if fails >= w.WAKE_TRIES else {}))
                    if fails >= w.WAKE_TRIES:  # liveness and the answers take the row from here
                        sup_state.emit(profile, "dead", task, session, reason=f"wake after the usage limit failed {fails} times")
            continue
        path = w.transcript(session)
        if path is None:
            continue
        hit = w.limit_reset(path)
        if hit and hit[0] != row.get("limit_seen"):
            until = _stamp(hit[1])
            with sup_state.locked(profile):
                sup_state.set_worker(profile, session, limited=until, limit_seen=hit[0])
                sup_state.emit(profile, "limited", task, session, resume_at=until)
            mem["limited_until"] = max(mem.get("limited_until", 0), hit[1] + LIMIT_GRACE)
            acts.append(f"limited {task} until {until}")
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        silent = time.time() - mtime
        if row.get("mode") == "headless" or silent < stall or row.get("stall_key") == mtime or w._pack_blocked(profile, task):
            continue
        import sup_topics
        agent = next((r for r in _agents_rows() or [] if r.get("sessionId") == session and r.get("pid") is not None), None)
        # gone (liveness decides), in a turn, a job holds a lease, or a background command still runs: a wake would stop it
        if agent is None or sup_topics._busy(agent) or _leased(task) or w.background_jobs(path):
            continue
        with sup_state.locked(profile):
            sup_state.set_worker(profile, session, stall_key=mtime)
            sup_state.emit(profile, "stalled", task, session, minutes=int(silent // 60))
        acts.append(f"stalled {task}")
        _wake_running(profile, row, w.STALL_TEXT.format(task=task, minutes=int(silent // 60)), "stalled", acts)


def _liveness(profile: str, mem: dict, acts: list[str]) -> None:
    w = _workers()
    rows = sup_state.live_workers(profile)
    found = _PASS["agents"] if "agents" in _PASS else \
        w.agents() if any(r.get("mode") != "headless" and r.get("state") != "starting" for r in rows) else None
    if found is not None:
        _PASS["agents"] = found
    for row in rows:
        task, session = row.get("task"), row["session"]
        if row.get("state") == "starting":
            if _age(row.get("started")) > w.STARTING_TTL:  # a start-worker that died: no session was recorded
                with sup_state.locked(profile):
                    sup_state.drop_worker(profile, session)
                acts.append(f"start abandoned {task}")
            continue
        if row.get("limited"):  # parked until the usage limit resets (_limits wakes it)
            continue
        if w.is_alive(row, found) is not False:  # None: `claude agents` failed, so nobody is declared dead
            continue
        if row.get("state") == "waiting":
            # claude reaps a bg session that sits blocked for 60 min: a waiting worker needs no process (as headless).
            # It stays `waiting` (a grant and the free-resource notice look for that state); the answer wakes it.
            if _once(mem, "parked", f"{session}:{row.get('waiting_for')}"):
                acts.append(f"parked {task} (session gone while waiting for {row.get('waiting_for') or 'an answer'})")
            continue
        if _closed_out(profile, task):  # the worker finished but never armed the run guard: no `done` was emitted
            with sup_state.locked(profile):
                sup_state.set_worker(profile, session, state="done")
                sup_state.emit(profile, "done", task, session, inferred=True)
            acts.append(f"done {task} (inferred)")
            continue
        restarts = row.get("restarts", 0)
        with sup_state.locked(profile):
            if restarts < w.DEAD_RESTARTS:
                sup_state.set_worker(profile, session, state="stopped", restarts=restarts + 1, restart_pending=True)
            else:
                unread = [n for n in sup_state.inbox(profile, task, unread_only=True) if not sup_state.is_note(n)]
                sup_state.set_worker(profile, session, state="stopped", dead_key=unread[-1]["id"] if unread else "",
                                     dead_touches=_owner_touches(profile))
                sup_state.emit(profile, "dead", task, session)
        if restarts < w.DEAD_RESTARTS:
            acts.append(f"dead {task}, restart {restarts + 1}")
        else:
            mem.setdefault("dead", []).append(session)
            acts.append(f"dead {task}")


def _reap(profile: str, mem: dict, acts: list[str]) -> None:
    """Only while a pack runs or a topic exists: otherwise no session of the profile can be an orphan worth a call."""
    w = _workers()
    import sup_topics
    if "agents" not in _PASS and not sup_topics.topics(profile) and \
            not any(p.get("state") == "running" for p in sup_state.list_packs(profile)):
        return
    acts.extend(w.reap(profile, _PASS["agents"]) if "agents" in _PASS else w.reap(profile))


def _leases(profile: str, mem: dict, acts: list[str]) -> None:
    with lease.locked() as d:
        found = [(p.stem, *lease.read(d, p.stem)) for p in sorted(d.glob("*.json"))]
    for res, rec, state in found:
        if state not in ("overdue", "owed") or rec is None:
            continue
        if _once(mem, "leases", f"{res}:{state}:{rec.get('pid')}:{rec.get('start')}"):
            task, session = rec.get("task"), rec.get("session")  # a lease may carry free text; emit refuses it
            _emit(profile, state, task if isinstance(task, str) and sup_state.TASK.match(task) else None,
                  session if isinstance(session, str) and sup_state.SESSION.match(session) else None, resource=res)
            acts.append(f"{state} {res}")


def _revive(profile: str, row: dict) -> dict:
    """An owner touch since a final `dead` gives the row its restarts back."""
    if row.get("dead_key") is not None and _owner_touches(profile) > row.get("dead_touches", 0):
        with sup_state.locked(profile):
            return sup_state.set_worker(profile, row["session"], dead_key=None, dead_touches=None, restarts=0, woken=None,
                                        wake_fail=0, wake_key=None)
    return row


def _answers(profile: str, mem: dict, acts: list[str]) -> None:
    w = _workers()
    for row in sup_state.workers(profile):
        row = _revive(profile, row)
        due = w.wake_due(profile, row)
        if due is None:
            continue
        (text, key), task, session = due, row["task"], row["session"]
        with sup_state.locked(profile):  # claim a slot first (`waking`, not `starting`: it expires without dropping the row)
            cur = sup_state.worker_for(profile, session=session)
            others = [x for x in sup_state.live_workers(profile) if x["session"] != session]
            others += [x for x in sup_state.workers(profile) if x["session"] != session and x.get("state") == "stopped"
                       and w._waking(x)]
            if cur is None or cur.get("state") not in ("stopped", "waiting") or len(others) >= sup_state.config(profile)["cap"]:
                continue
            sup_state.set_worker(profile, session, waking=sup_state.now())
            unread = [n for n in sup_state.inbox(profile, task, unread_only=True) if not sup_state.is_note(n)]
        ok = w.wake(profile, session, text)
        why = "" if ok else (w.WAKE_SAID[-1] if w.WAKE_SAID else "no reason given")
        with sup_state.locked(profile):
            if ok:
                pid = {"pid": ok} if type(ok) is int else {}
                sup_state.set_worker(profile, session, state="running", waiting_for=None, restart_pending=False, waking=None,
                                     wake_fail=0, wake_key=None, woken=unread[-1]["id"] if unread else None,
                                     dead_key=None, dead_touches=None, limited=None, **pid)
                questions = [n["q"] for n in unread if n.get("q")]
                reason = "dead" if cur.get("restart_pending") else "answer"
                if reason == "answer" and not questions and unread and unread[-1].get("resource"):
                    reason = "resource"
                sup_state.emit(profile, "restarted", task, session, reason=reason, questions=" ".join(questions))
            else:
                fails = (cur.get("wake_fail", 0) if cur.get("wake_key") == key else 0) + 1
                sup_state.set_worker(profile, session, waking=None, wake_fail=fails, wake_key=key)
                if fails >= w.WAKE_TRIES:
                    sup_state.emit(profile, "dead", task, session, reason=f"wake failed {fails} times: {why}")
        if ok:
            acts.append(f"restarted {task}")
            continue
        acts.append(f"wake failed {task}: {why}")
        if fails >= w.WAKE_TRIES:
            acts.append(f"dead {task}")


def _free(profile: str, mem: dict, acts: list[str]) -> None:
    cfg = sup_state.config(profile)
    events = sup_state.events_since(profile, 0)
    for row in sup_state.workers(profile):
        res, task = row.get("waiting_for"), row.get("task")
        if row.get("state") != "waiting" or not res or not task or not sup_state.RES.match(res):
            continue
        with lease.locked() as d:
            _, state = lease.read(d, res)
        mine = [e for e in events if e.get("task") == task and e.get("resource") == res]
        need = next((e for e in reversed(mine) if e["kind"] == "need"), None)
        after = [e for e in mine if e["id"] > (need or {"id": 0})["id"]]
        grant = next((e for e in reversed(after) if e["kind"] == "granted"), None)
        if state != "free" or not (grant or res in cfg.get("auto", [])):
            continue
        key = f"{task}:{res}:{need['id'] if need else 0}"
        if _once(mem, "free", key):
            minutes = (grant or {}).get("minutes") or (need or {}).get("minutes") or 30
            with sup_state.locked(profile):
                sup_state.inbox_add(profile, task, f'free: run "at sup need {res} --minutes {minutes}" again', resource=res)
            acts.append(f"free {res} for {task}")


BACKOFF = {0: 300.0, 1: 300.0, 2: 900.0}  # seconds before the next try: 0 = refused before `claude` ran (no limit), 1 and 2 = failures inside `claude`; then never


def _task_hash(profile: str, task: str) -> str:
    hub = _cwd(profile)
    files = sorted(Path(hub).glob(f"docs/tasks_manager/_todos/{task}-*.md")) if hub else []
    h = hashlib.sha1()
    for f in files:
        try:
            h.update(f.read_bytes())
        except OSError:
            pass
    return h.hexdigest()


def _start(profile: str, task: str) -> tuple[int, str]:
    """`at sup start-worker`; when a bg start dies on "… not trusted", switch the profile to headless and retry once."""
    headless = sup_state.config(profile).get("worker_mode") == "headless"
    rc, reason = _run_at(profile, ["sup", "start-worker", task, *(["--headless"] if headless else [])])
    if rc != 0 and not headless and "not trusted" in reason:
        sup_state.set_config(profile, worker_mode="headless")
        _log(profile, f"start-worker {task}: {reason}; worker_mode is now headless")
        rc, reason = _run_at(profile, ["sup", "start-worker", task, "--headless"])
    return rc, reason


def _repair_tips(profile: str, pack: dict, acts: list[str]) -> None:
    """Before a start: a pack repo whose branch was reset off its recorded tip takes the branch head, once no task holds it
    (sup_workers.repair_tips). The first pass after a landing runs this before it starts the next task on that repo."""
    try:
        acts.extend(_workers().repair_tips(profile, pack["name"]))
    except Exception as e:  # a git or map refusal only leaves the tip stale; status still says so
        _log(profile, f"repair tips of {pack['name']}: {e}")


def _starts(profile: str, mem: dict, acts: list[str]) -> None:
    """A start refused before `claude` ran starts no session, so it is tried again every 5 minutes without limit, and at once
    when the owner touches or the pack file or the task file changes; a start that failed inside `claude` is tried again after
    BACKOFF (5 minutes, then 15, then only on a change). `start_refused` is sent once per task and reason."""
    tried, backoff = mem.setdefault("start_tried", {}), mem.setdefault("start_backoff", {})
    for pack in sup_state.list_packs(profile):
        if pack.get("state") == "running" and pack.get("branches"):
            _repair_tips(profile, pack, acts)
    for task in _workers().next_tasks(profile):
        key = [_owner_touches(profile), json.dumps(sup_state.pack_of(profile, task), sort_keys=True), _task_hash(profile, task)]
        if tried.get(task) == key:
            bo = backoff.get(task) or {"n": 0, "at": 0}  # a memory written before the retry rule has no entry: retry
            if time.time() - bo["at"] < BACKOFF.get(bo["n"], float("inf")):
                continue
        else:
            backoff.pop(task, None)
        rc, reason = _start(profile, task)
        if rc == 0:
            tried.pop(task, None)
            backoff.pop(task, None)
            acts.append(f"started {task}")
            continue
        tried[task] = key
        # the texts of sup_workers' start: a pack or file name with "claude" in it is not a failure of claude
        in_claude = any(t in reason for t in ("cannot start claude:", "claude --bg failed:", "not in `claude agents`"))
        backoff[task] = {"n": backoff.get(task, {"n": 0})["n"] + 1 if in_claude else 0, "at": time.time()}
        _log(profile, f"start-worker {task} refused: {reason}")
        if _once(mem, "start_refused", f"{task}:{reason}"):
            _emit(profile, "start_refused", task, reason=reason)
            acts.append(f"start_refused {task}")
        _remember(profile, mem)


def _tip(profile: str, task: str) -> str:
    hub = _cwd(profile)
    if hub is None:
        return ""
    try:
        p = subprocess.run(["git", "-C", hub, "rev-parse", "--verify", "-q", f"refs/heads/task/{task}"], capture_output=True,
                           text=True, timeout=30, env=_env(profile))
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip()


def _hub_dirt(profile: str) -> str:
    """A hash of `git status --porcelain` in the hub: a landing refused for a dirty hub is retried once the hub changes."""
    hub = _cwd(profile)
    if hub is None:
        return ""
    try:
        p = subprocess.run(["git", "-C", hub, "status", "--porcelain"], capture_output=True, text=True, timeout=30, env=_env(profile))
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return hashlib.sha1(p.stdout.encode("utf-8", "surrogateescape")).hexdigest()


def hub_dirty_warning(hub) -> str | None:
    """The warning `init` and `watch start` print when the hub checkout has uncommitted changes (a landing may refuse then)."""
    try:
        p = subprocess.run(["git", "-C", str(hub), "status", "--porcelain"], capture_output=True, text=True, timeout=30,
                           env=_workers().clean_env())
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode or not p.stdout.strip():
        return None
    return (f"warning: the hub {hub} has {len(p.stdout.splitlines())} uncommitted change(s); `at sup land` refuses on "
            f"a staged or modified file, and on an untracked one the landing would overwrite")


def _landing(profile: str, mem: dict, acts: list[str]) -> None:
    """A refused landing is tried again only when the tip of task/<ID> changes, the owner touches or the hub's
    `git status` changes. A final-dead worker is landed only when it was not waiting and its task is closed out on its
    branch; otherwise it is skipped quietly."""
    if sup_state.config(profile).get("land") != "auto":
        return
    tried = mem.setdefault("land_tried", {})
    for row in sup_state.workers(profile):
        task = row.get("task")
        gone = row.get("state") == "stopped" and row.get("session") in mem.get("dead", [])
        if gone and (row.get("waiting_for") or not _closed_out(profile, task)):
            continue  # died mid-task (waiting, or not closed out on its branch): nothing to land, no land_refused
        if not task or task in mem.get("landed", []) or not (row.get("state") == "done" or gone):
            continue
        pack = sup_state.pack_of(profile, task)
        if pack and pack.get("state") in ("paused", "closed"):
            continue
        if _workers()._landed(profile, task, _hub(profile)):
            continue  # landed by hand (`at sup land`): _settle closes the row
        key = [_tip(profile, task), _owner_touches(profile), _hub_dirt(profile)]
        if tried.get(task) == key:
            continue
        rc, reason = _run_at(profile, ["sup", "land", task])
        if rc == 0:
            tried.pop(task, None)
            mem.setdefault("landed", []).append(task)
            if not any(e.get("kind") == "landed" and e.get("task") == task for e in sup_state.events_since(profile, 0)):
                _emit(profile, "landed", task, row.get("session"))  # `at sup land` emits it itself; this is the fallback
            acts.append(f"landed {task}")
        else:
            tried[task] = key
            repaired = _land_repair(profile, task, reason, mem, acts)
            _emit(profile, "land_refused", task, row.get("session"), reason=reason, **({"repair": True} if repaired else {}))
            acts.append(f"land_refused {task}")
            if repaired:
                acts.append(repaired)
        _remember(profile, mem)


LAND_REPAIRS = 2  # config `land_repairs`: worker restarts per task after a refusal the worker can fix (0 = off)
# refusals of `at sup land` that the task's own worker fixes on its branch; any other one is the owner's (a dirty hub,
# a checkout on the wrong branch, files the supervisor's sessions load)
WORKER_FIXABLE = ("is not closed out on", "task worktree", "conflict landing", "required check not run",
                  "lacks archived evidence", "git cannot compute the merge")


def _land_repair(profile: str, task: str, reason: str, mem: dict, acts: list[str]) -> str | None:
    """A refusal the worker can fix restarts the task's worker (`start-worker --repair`) with the refusal in its inbox,
    up to `land_repairs` times per task; returns the act, or None when the refusal goes to the owner instead."""
    limit = sup_state.config(profile).get("land_repairs", LAND_REPAIRS)
    done = mem.setdefault("land_repairs", {})
    if not any(k in reason for k in WORKER_FIXABLE) or not isinstance(limit, int) or done.get(task, 0) >= limit:
        return None
    if any(w.get("task") == task for w in sup_state.live_workers(profile)):
        return None
    with sup_state.locked(profile):
        nid = sup_state.inbox_add(profile, task, f"landing refused: {reason}. Fix it on task/{task}, close out again and "
                                                 "end on `Run: DONE`; the watcher lands it.")
    headless = sup_state.config(profile).get("worker_mode") == "headless"
    rc, why = _run_at(profile, ["sup", "start-worker", task, "--repair", *(["--headless"] if headless else [])])
    if rc != 0:
        with sup_state.locked(profile):
            sup_state.inbox_ack(profile, task, nid)
        _log(profile, f"repair start-worker {task} refused: {why}")
        return None
    done[task] = done.get(task, 0) + 1
    new = sup_state.worker_for(profile, task=task)
    _emit(profile, "restarted", task, new["session"] if new else None, reason="land_refused")
    return f"restarted {task} (land_refused {done[task]}/{limit})"


def _hub(profile: str):
    hub = _cwd(profile)
    return Path(hub) if hub else None


def _settle(profile: str, mem: dict, acts: list[str]) -> None:
    """A landed task's idle row becomes `done` and the watcher's own open queue entries of that task are closed."""
    w = _workers()
    live = {r["session"] for r in sup_state.live_workers(profile)}
    for row in sup_state.workers(profile):
        task = row.get("task")
        if row["session"] in live or not task or not sup_state.TASK.match(task):
            continue
        open_ = [q for q in sup_state.queue(profile) if q.get("task") == task and q.get("source") == "watcher"]
        if row.get("state") != "stopped" and not open_:
            continue
        if not w._landed(profile, task, _hub(profile)):
            continue
        with sup_state.locked(profile):
            if row.get("state") == "stopped":
                sup_state.set_worker(profile, row["session"], state="done")
            for q in open_:
                sup_state.queue_close(profile, q["id"], "landed", "watcher")
        acts.append(f"settled {task}")


NOTIFY = ("dead", "start_refused", "land_refused", "owed", "overdue", "ticks_paused", "limited")


def _notices(profile: str, mem: dict, acts: list[str]) -> None:
    """Notify on trouble. Retries of the same open landing refusal share one queue entry."""
    last = mem.get("notice_id", 0)
    for e in sup_state.events_since(profile, last):
        last = max(last, e["id"])
        kind, task = e.get("kind"), e.get("task")
        if not (kind in NOTIFY or (kind == "stopped" and e.get("status") in ("BLOCKED", "GAVE_UP"))):
            continue
        if kind == "land_refused" and e.get("repair"):
            continue  # the worker was restarted to fix it (_land_repair): the owner hears only if that fails
        if kind == "limited" and not _once(mem, "limit_notice", str(e.get("resume_at"))):
            continue  # the limit is the account's: one notice per reset, however many workers hit it
        what = f"{kind} {e.get('status') or ''}".strip()
        detail = e.get("reason") or e.get("resource") or (f"until {e['resume_at']}" if e.get("resume_at") else "")
        question = f"{what} {task or ''}: {detail}".strip()
        fields = {"notice": kind, "event": e["id"]}
        with sup_state.locked(profile):
            if kind == "land_refused":
                # Retries can be triggered by unrelated writes in the hub. Keep distinct refusal
                # reasons visible even when their first 200 display characters are identical.
                key = hashlib.sha256(question.encode()).hexdigest()
                fields["key"] = key
                existing = next((q for q in sup_state.queue(profile) if q.get("source") == "watcher"
                                 and q.get("task") == task and q.get("notice") == kind
                                 and (q.get("key") == key or ("key" not in q and q.get("question") == question))), None)
                if existing:
                    sup_state.queue_mark(profile, existing["id"], **fields)
                    continue
            owner = kind == "land_refused"  # nothing else lands it: a blocking entry for the owner, first in `at sup status`
            qid = sup_state.queue_add(profile, task if task and sup_state.TASK.match(task) else None,
                                      question[:200], source="watcher", blocking=owner)
            if owner:
                fields["for_owner"] = True
            sup_state.queue_mark(profile, qid, **fields)
        notify(profile, f"{profile}: {what} {task or ''}".strip(), acts, f"{what} {task or ''}".strip())
    mem["notice_id"] = last


STALE_NOTICES = ("dead", "start_refused", "land_refused", "stopped")  # closed once the task starts, wakes or lands again
AGAIN = ("started", "restarted", "landed")


def _stale(profile: str, mem: dict, acts: list[str]) -> None:
    """Close the watcher's own notices that went stale and the tick's escalations of an event that is handled or moot.
    Only entries that carry their event id (`event`): an older entry is left for the owner."""
    events = sup_state.events_since(profile, 0)
    byid = {e["id"]: e for e in events}
    closes = []
    for q in sup_state.queue(profile):
        task, ev = q.get("task"), q.get("event")
        if not task or not isinstance(ev, int):
            continue
        later = [e for e in events if e["id"] > ev and e.get("task") == task]
        if q.get("source") == "watcher" and q.get("notice") in STALE_NOTICES:
            again = next((e for e in later if e["kind"] in AGAIN), None)
            if again:
                closes.append((q["id"], f"moot: {task} {again['kind']} (event {again['id']})"))
        elif q.get("source") == "tick" and ev in byid:
            e = byid[ev]
            later = [x for x in events if x["id"] > q.get("after", ev) and x.get("task") == task]
            row = sup_state.worker_for(profile, task=task)
            waits = e.get("q") if e["kind"] == "ask" else e.get("resource")
            if e["kind"] == "ask" and any(r.get("id") == waits and r.get("answer") is not None for r in sup_state.queue(profile, open_only=False)):
                closes.append((q["id"], f"handled: {waits} is answered"))
            elif e["kind"] == "need" and any(x["kind"] in ("granted", "denied", "released") and x.get("resource") == waits for x in later):
                closes.append((q["id"], f"handled: {waits} was granted, denied or released"))
            elif any(x["kind"] == "landed" for x in later) or not row or row.get("state") == "done":
                closes.append((q["id"], f"moot: {task} is done"))
            elif row.get("waiting_for") != waits:
                closes.append((q["id"], f"moot: {task} no longer waits for {waits}"))
    if not closes:
        return
    with sup_state.locked(profile):
        for qid, why in closes:
            if sup_state.queue_close(profile, qid, why, "sup"):
                acts.append(f"closed {qid}: {why}")


def _owner(profile: str, mem: dict, acts: list[str]) -> None:
    """One `at notify` when every live worker waits on the owner (once per set of open questions), and, with config key
    owner_remind_minutes, a reminder at that interval while every live worker stays blocked on the owner."""
    waits = sup_state.owner_waiting(profile)
    if not waits:
        mem.pop("owner", None)
        return
    ids, tasks = {q["id"] for q in waits}, {q.get("task") for q in waits}
    live = sup_state.live_workers(profile)
    blocked = bool(live) and all(w.get("state") == "waiting" and (w.get("waiting_for") in ids or w.get("task") in tasks)
                                 for w in live)
    o = mem.setdefault("owner", {"key": None, "at": time.time()})
    key = ",".join(sorted(ids, key=lambda i: int(i[1:]) if i[1:].isdigit() else 0))

    def cut(v, n: int) -> str:
        t = " ".join(str(v or "-").split())
        return t if len(t) <= n else t[: n - 1] + "…"

    def say(head: str) -> None:
        body = "; ".join(f"{q['id']} {q.get('task') or '-'}: {cut(q.get('note') or q.get('question'), 80)}"
                         f" (recommend: {cut(q.get('recommendation'), 40)})" for q in waits)
        notify(profile, f"{profile}: {head}: {body}"[:900])
        o["at"] = time.time()
        acts.append(f"{head}: {key}")

    if blocked and o.get("key") != key:
        o["key"] = key
        say("all packs blocked on you")
        return
    remind = sup_state.config(profile).get("owner_remind_minutes") or 0
    if blocked and isinstance(remind, (int, float)) and remind > 0 and time.time() - o["at"] >= remind * 60:
        say("still waiting on you")


PACK_STALL_MINUTES = 15  # config `pack_stall_minutes` (0 = off)


def _pack_stall(profile: str, mem: dict, acts: list[str]) -> None:
    """A running pack that is not all landed and has had no live worker for `pack_stall_minutes` gets one blocking entry
    for the owner, naming each task's state, and a notice. The entry closes itself once a worker of the pack runs again,
    and the next stall is told again."""
    minutes = sup_state.config(profile).get("pack_stall_minutes", PACK_STALL_MINUTES)
    if not isinstance(minutes, (int, float)) or isinstance(minutes, bool) or minutes <= 0:
        return
    import sup_digest
    idle, hub = mem.setdefault("pack_idle", {}), _hub(profile)
    live = {w.get("task") for w in sup_state.live_workers(profile)}
    for pack in sup_state.list_packs(profile):
        name, rec = pack["name"], idle.get(pack["name"])
        moving = pack.get("state") != "running" or any(t in live for t in pack.get("tasks", []))
        if not moving and hub is not None:
            try:
                states = sup_digest.task_states(profile, pack, hub)
            except Exception:
                continue
            moving = all(v == "landed" for v in states.values())
        if moving:
            if rec and rec.get("q"):
                with sup_state.locked(profile):
                    if sup_state.queue_close(profile, rec["q"], f"moot: pack {name} moves again", "sup"):
                        acts.append(f"closed {rec['q']}: pack {name} moves again")
            idle.pop(name, None)
            continue
        if rec is None:
            idle[name] = {"since": time.time()}
            continue
        if rec.get("q") or time.time() - rec["since"] < minutes * 60:
            continue
        text = (f"pack {name} has had no live worker for {int(minutes)}+ minutes and is not landed: "
                + ", ".join(f"{t} {s}" for t, s in states.items()) + "; see `at sup status`")
        with sup_state.locked(profile):
            rec["q"] = sup_state.queue_add(profile, None, text[:200], source="watcher", blocking=True)
            sup_state.queue_mark(profile, rec["q"], for_owner=True, notice="pack_stalled")
        notify(profile, f"{profile}: {text}"[:900], acts, f"pack stalled {name}")


EXPIRY_NOTICE = 3600.0  # seconds before a chat token expires when the owner is told


def _chat_expiry(profile: str, mem: dict, acts: list[str]) -> None:
    """`at notify` once per token and expiry, an hour before the profile's chat token expires; a renewal is a new expiry.
    The notice names the session prefix: a closed chat's token still expires, and the owner tells them apart by it."""
    import sup_tick
    now = time.time()
    for _, rec in sup_tick.chat_tokens(profile):
        exp = float(rec["expires"])
        short = str(rec.get("session_id"))[:8]
        if now < exp <= now + EXPIRY_NOTICE and _once(mem, "chat_expiry", f"{short}:{int(exp)}"):
            at = time.strftime("%H:%M", time.localtime(exp))
            notify(profile, f"{profile}: chat {short} token expires at {at}: run at sup chat --renew --session {short}")
            acts.append(f"chat {short} token expires {at}")


TOKEN_BUDGET = 5_000_000  # config `token_budget_per_task` (input-equivalent tokens per task, every session summed; 0 = off)


def task_spend(profile: str, row: dict, mem: dict) -> int | None:
    """Input-equivalent tokens a task spent across every session it ran in: the `started` and `restarted` events name
    them, and a handoff or a restart starts a new one. A finished session's total is kept in mem["spend"], so its
    transcripts are read once. None when no transcript is found."""
    import sup_digest
    task, cur = row.get("task"), row.get("session")
    sessions = list(dict.fromkeys([*(e.get("session") for e in sup_state.events_since(profile, 0)
                                     if e.get("task") == task and e.get("kind") in ("started", "restarted")
                                     and isinstance(e.get("session"), str)), cur]))
    done = mem.setdefault("spend", {})
    total, found = 0, False
    for session in sessions:
        if session in done and session != cur:
            total, found = total + done[session], True
            continue
        use = sup_digest.worker_usage({**row, "session": session})
        if use:
            total, found = total + use["ieq"], True
            if session != cur:
                done[session] = use["ieq"]
    return total if found else None


def _budget(profile: str, mem: dict, acts: list[str]) -> None:
    """Config `token_budget_per_task` (default TOKEN_BUDGET, 0 = off): a task whose spend over all its sessions
    (task_spend) passed it gets one inbox note to stop on the `token budget` owner act, and the owner one `at notify`,
    once per task. RM-321 spent about 9M over 8 sessions while each session stayed under any per-session limit."""
    budget = sup_state.config(profile).get("token_budget_per_task", TOKEN_BUDGET)
    if not isinstance(budget, (int, float)) or isinstance(budget, bool) or budget <= 0:
        return
    import sup_digest
    for row in sup_state.workers(profile):
        task = row.get("task")
        if row.get("state") in ("done", "starting") or not task or task in mem.get("budget", []):
            continue
        ieq = task_spend(profile, row, mem)
        if ieq is None or ieq <= budget:
            continue
        spent = sup_digest.short_tokens(ieq)
        text = (f"token budget: {spent} input-equivalent tokens spent on this task, past its budget of "
                f"{sup_digest.short_tokens(budget)}. Start no more review or fix rounds: commit what you have, record "
                f"the open findings in state.md, and end on `Run: BLOCKED owner-only: token budget: {spent} spent | reply: <new budget or stop>`.")
        with sup_state.locked(profile):  # the note file: hooks/sup-note.sh shows it to the busy worker after a Bash call
            sup_state.inbox_add(profile, task, text)
            sup_state.note_flag(profile, task, text)
        _once(mem, "budget", task)  # only after the note is written: a failed add is tried again next pass
        notify(profile, f"{profile}: {task} spent {spent} tokens, past its budget; told to stop for you")
        acts.append(f"budget {task} {spent}")


CONTEXT_BUDGET = 150000  # config `context_budget` (tokens of context of a worker's main thread; 0 = off)
MAX_HANDOFFS = 5  # config `max_handoffs`: fresh sessions per task after a context handoff; past it the stop is GAVE_UP


def _int_key(profile: str, key: str, default: int) -> int:
    """Config `key` when it is a non-negative integer, else `default`."""
    v = sup_state.config(profile).get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else default


def _context(profile: str, mem: dict, acts: list[str]) -> None:
    """Config `context_budget` (default CONTEXT_BUDGET, 0 = off): a `running` worker whose current context
    (sup_digest.worker_usage) is past it gets one inbox note per session: finish the phase, write the handoff into
    state.md, commit and end the turn with `Run: HANDOFF` (the run guard's stop line; _handoffs takes it from there).
    The note also goes to notes/<TASK> for hooks/sup-note.sh, and the row records it (`context_note`), without which
    sup_event refuses a HANDOFF stop."""
    budget = _int_key(profile, "context_budget", CONTEXT_BUDGET)
    if budget <= 0:
        return
    import sup_digest
    for row in sup_state.workers(profile):
        task, session = row.get("task"), row.get("session")
        if row.get("state") != "running" or not task or session in mem.get("context", []):
            continue
        use = sup_digest.worker_usage(row)
        if not use or use["context"] <= budget:
            continue
        ctx = sup_digest.short_tokens(use["context"])
        text = (f"context budget: your context is {ctx} tokens, past the budget of {sup_digest.short_tokens(budget)}. "
                "Start no new phase: finish the phase you are on, write `Note: handoff: <next row; open findings; anything "
                "a fresh session needs>` into state.md, commit, and end your turn with the line `Run: HANDOFF`. A fresh "
                "session resumes from state.md.")
        with sup_state.locked(profile):  # context_note: sup_event accepts a HANDOFF stop only from a row that was told
            aid = sup_state.inbox_add(profile, task, text)
            sup_state.note_flag(profile, task, text)
            sup_state.set_worker(profile, session, context_note=aid)
        _once(mem, "context", session)  # only after the note is written: a failed add is tried again next pass
        acts.append(f"context {task} {ctx}")


def _handoffs(profile: str, mem: dict, acts: list[str]) -> None:
    """A `stopped (status HANDOFF)` of the task's current stopped row starts a fresh session for the task in the same
    worktree (`at sup start-worker <ID> --handoff`, after `claude stop` of the old bg session) and emits `restarted`
    (reason handoff) on the new session; the new row starts with no dead restarts. Config `max_handoffs` (default
    MAX_HANDOFFS) per task: past it the stop becomes `stopped (status GAVE_UP)`, which _notices reports to the owner.
    The row is found by the event's session, else by its task (as sup_event: a bg-spare hook may carry another session
    id). Before the start the task's unread `context budget:` notes are acknowledged and notes/<TASK> removed, so the
    fresh session does not hand off again at once.
    A refused start is tried again next pass (`start_refused` once per reason); a start that failed after dropping
    the old row leaves the task to _starts. Runs before _answers, so an unread budget note never wakes the old session."""
    w, cap = _workers(), _int_key(profile, "max_handoffs", MAX_HANDOFFS)
    seen, counts = mem.setdefault("handoff_seen", []), mem.setdefault("handoffs", {})
    for e in sup_state.events_since(profile, 0):
        if e.get("kind") != "stopped" or e.get("status") != "HANDOFF" or e["id"] in seen:
            continue
        task, session = e.get("task"), e.get("session")
        row = (sup_state.worker_for(profile, session=session) if session else None) or \
            (sup_state.worker_for(profile, task=task) if task else None)  # a bg-spare hook may carry another session id
        if row is None or row.get("task") != task or row.get("state") != "stopped" or row.get("stopped_by") == "owner":
            seen.append(e["id"])  # woken, stopped by the owner, or replaced since: nothing to hand off
            continue
        if w._pack_blocked(profile, task):
            continue  # handed off once the pack runs again
        session = row["session"]
        if counts.get(task, 0) >= cap:
            seen.append(e["id"])
            with sup_state.locked(profile):  # a budget note is no answer (wake_due), so it never wakes the old session
                sup_state.emit(profile, "stopped", task, session, status="GAVE_UP",
                               reason=f"context handoff cap of {cap} reached")
            acts.append(f"handoff cap {task}")
            continue
        with sup_state.locked(profile):  # the budget notes are handled: the fresh session must not hand off again at once
            for n in sup_state.inbox(profile, task, unread_only=True):
                if str(n.get("text", "")).startswith("context budget:"):
                    sup_state.inbox_ack(profile, task, n["id"])
            sup_state.note_clear(profile, task)
        if row.get("mode") != "headless":
            w._stop_session(session)  # its turn ended; the fresh session takes the worktree
        rc, reason = _run_at(profile, ["sup", "start-worker", task, "--handoff",
                                       *(["--headless"] if row.get("mode") == "headless" else [])])
        if rc != 0:
            _log(profile, f"handoff start-worker {task} refused: {reason}")
            if _once(mem, "start_refused", f"{task}:{reason}"):
                _emit(profile, "start_refused", task, reason=reason)
                acts.append(f"start_refused {task}")
            continue
        seen.append(e["id"])
        counts[task] = counts.get(task, 0) + 1
        new = sup_state.worker_for(profile, task=task)
        _emit(profile, "restarted", task, new["session"] if new else None, reason="handoff")
        acts.append(f"restarted {task} (handoff)")


ASK_BUSY_MINUTES = 30  # config `ask_busy_minutes` (0 = off)


def _ask_busy(profile: str, mem: dict, acts: list[str]) -> None:
    """A `running` worker whose task has an open non-blocking worker question older than config `ask_busy_minutes`
    (default ASK_BUSY_MINUTES, 0 = off), with no event of the task since that question's `ask`, may be polling its inbox
    while `claude agents` shows it busy: one owner notice per question (queue entry, source `watcher`, and `at notify`).
    Only when its transcript is also silent that long or shows a background command still running
    (sup_workers.background_jobs, the stall check's test): a worker busy in its own turn writes its transcript.
    The worker is neither woken nor stopped."""
    minutes = _int_key(profile, "ask_busy_minutes", ASK_BUSY_MINUTES)
    if minutes <= 0:
        return
    events = sup_state.events_since(profile, 0)
    w = _workers()
    running = {r["task"]: r for r in sup_state.workers(profile) if r.get("state") == "running" and r.get("task")}
    for q in sup_state.queue(profile):
        task, qid = q.get("task"), q.get("id")
        if task not in running or q.get("blocking") or q.get("source", "worker") != "worker" or qid in mem.get("ask_busy", []):
            continue
        if _age(q.get("ts")) < minutes * 60:
            continue
        ask = next((e["id"] for e in events if e.get("kind") == "ask" and e.get("q") == qid), None)
        if ask is None or any(e["id"] > ask and e.get("task") == task for e in events):
            continue
        path = w.transcript(running[task]["session"]) if w._session_ok(running[task].get("session")) else None
        try:
            silent = time.time() - path.stat().st_mtime if path else 0.0
        except OSError:
            silent = 0.0
        if path is None or (silent < minutes * 60 and not w.background_jobs(path)):
            continue  # no transcript to judge by, or the worker is working in its turn
        text = f"{task} busy with open question {qid} for {minutes}+ minutes and no event since: it may be polling its inbox"
        with sup_state.locked(profile):
            sup_state.queue_add(profile, task, text, source="watcher", blocking=False)
        _once(mem, "ask_busy", qid)  # only after the entry is written
        notify(profile, f"{profile}: {text}")
        acts.append(f"ask busy {task} {qid}")


def _pid_file_alive(path: Path) -> bool:
    try:
        pid = int(path.read_text().split()[0])
        os.kill(pid, 0)
    except (OSError, ValueError, IndexError):
        return False
    return True


def _run_tick(profile: str) -> bool:
    """Run `at sup tick` and wait. The tick writes tick.pid itself; a killed tick leaves a stale pid that is not alive."""
    proc = subprocess.Popen([_at(), "sup", "tick", "--profile", profile], env=_env(profile), cwd=_cwd(profile),
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    end = time.time() + TICK_TIMEOUT
    while proc.poll() is None:
        if STOP or time.time() >= end:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            return False
        time.sleep(0.2)
    return proc.returncode == 0


def _tick(profile: str, mem: dict, acts: list[str]) -> None:
    if time.time() < mem.get("limited_until", 0):  # the account is at its usage limit: a tick would only fail
        return
    if mem.get("paused") is not None:
        if _owner_touches(profile) == mem["paused"]:
            return
        mem["paused"], mem["tick_fail"] = None, 0
    if not sup_state.events_since(profile) or _pid_file_alive(sup_state.profile_dir(profile) / "tick.pid"):
        return
    if _run_tick(profile):
        mem["tick_fail"] = 0
        acts.append("tick")
        return
    mem["tick_fail"] = mem.get("tick_fail", 0) + 1
    _emit(profile, "tick_failed", reason=f"failure {mem['tick_fail']} of {TICK_TRIES}")
    acts.append("tick_failed")
    if mem["tick_fail"] >= TICK_TRIES:
        mem["paused"] = _owner_touches(profile)
        _emit(profile, "ticks_paused", reason="3 failed ticks in a row; resumes after an owner touch")
        acts.append("ticks_paused")


def step(profile: str, hub=None, tick: bool = True) -> list[str]:
    """One pass; returns the actions taken. watch.json is saved after every step that changed it."""
    mem, acts = _memory(profile), []
    _PASS.clear()
    saved = json.dumps(mem, sort_keys=True)
    try:
        for part in (_limits, _liveness, _reap, _leases, _handoffs, _answers, _free, _starts, _landing, _settle, _notices, _stale,
                     _owner, _pack_stall, _chat_expiry, _budget, _context, _ask_busy) + ((_tick,) if tick else ()):
            try:
                part(profile, mem, acts)
            except Exception:
                _log(profile, f"pass failed in {part.__name__}:\n" + traceback.format_exc())
            now = json.dumps(mem, sort_keys=True)
            if now != saved:
                _remember(profile, mem)
                saved = now
    finally:
        _remember(profile, mem)
    for a in acts:
        _log(profile, a)
    return acts


# ---- the process -----------------------------------------------------------------------

def _pid_path(profile: str) -> Path:
    return sup_state.profile_dir(profile) / "watch.pid"


def running_pid(profile: str) -> int | None:
    """The pid in watch.pid when it is alive with the recorded start time; a reused pid is not the watcher."""
    try:
        pid, started = _pid_path(profile).read_text().split()
        os.kill(int(pid), 0)
    except (OSError, ValueError):
        return None
    return int(pid) if str(lease.start_time(int(pid))) == started else None


def _claim(profile: str) -> bool:
    p = _pid_path(profile)
    if running_pid(profile):
        return False
    p.unlink(missing_ok=True)
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as fh:
        fh.write(f"{os.getpid()} {lease.start_time(os.getpid())}\n")
    return True


def loop(profile: str, interval: float, tick: bool) -> int:
    global STOP
    if not _claim(profile):
        return 3

    def _stop(*_):
        global STOP
        STOP = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    _log(profile, f"watcher started pid {os.getpid()} interval {interval} tick {tick}")
    try:
        while not STOP:
            try:
                step(profile, None, tick)
            except Exception:
                _log(profile, "pass failed:\n" + traceback.format_exc())
            end = time.time() + interval
            while not STOP and time.time() < end:
                time.sleep(min(0.2, max(0.0, end - time.time())))
    finally:
        _log(profile, "watcher stopped")
        if _pid_path(profile).read_text().split()[:1] == [str(os.getpid())]:
            _pid_path(profile).unlink(missing_ok=True)
    return 0


# ---- commands --------------------------------------------------------------------------

def _profile(args) -> str | None:
    try:
        profile = sup_state.current_profile(getattr(args, "profile", None))
    except ValueError as e:
        print(f"at: sup: {e}", file=sys.stderr)
        return None
    if profile is None:
        print("at: sup: no profile: pass --profile or set AGENTS_SUPERVISOR", file=sys.stderr)
    return profile


def _chat_only() -> bool:
    import sup_ask
    return sup_ask.require_chat()


def cmd_start(args) -> int:
    if _worker_session() or not _chat_only():
        return 3
    profile = _profile(args)
    if profile is None:
        return 2
    if args.interval <= 0:
        print("at: sup: --interval must be positive", file=sys.stderr)
        return 2
    if running_pid(profile):
        print(f"at: sup: a watcher is already running for {profile} (pid {running_pid(profile)})", file=sys.stderr)
        return 3
    if not getattr(args, "no_notify", False) and not notify_command(profile):
        print(f"at: sup: {NOTIFY_OFF}; set one, or pass --no-notify to watch without it", file=sys.stderr)
        return 3
    cmd = [sys.executable, str(Path(__file__).resolve()), "run", "--profile", profile, "--interval", str(args.interval)]
    log = open(sup_state.profile_dir(profile) / "watch.log", "a")
    proc = subprocess.Popen(cmd + (["--no-tick"] if args.no_tick else []), stdin=subprocess.DEVNULL, stdout=log,
                            stderr=log, start_new_session=True, close_fds=True, env=_env(profile))
    log.close()
    end = time.time() + 5
    while running_pid(profile) != proc.pid and proc.poll() is None and time.time() < end:
        time.sleep(0.05)
    if running_pid(profile) != proc.pid:
        print(f"at: sup: watcher for {profile} did not start (see watch.log)", file=sys.stderr)
        return 3
    print(f"watcher started for {profile} (pid {proc.pid})")
    if (hub := _cwd(profile)) and (warn := hub_dirty_warning(hub)):
        print(warn)
    return 0


def cmd_stop(args) -> int:
    if _worker_session() or not _chat_only():
        return 3
    profile = _profile(args)
    if profile is None:
        return 2
    pid = running_pid(profile)
    if pid is None:
        _pid_path(profile).unlink(missing_ok=True)
        print(f"no watcher running for {profile}")
        return 0
    os.kill(pid, signal.SIGTERM)
    end = time.time() + 10
    while running_pid(profile) and time.time() < end:
        time.sleep(0.05)
    if running_pid(profile):
        print(f"at: sup: watcher pid {pid} did not stop", file=sys.stderr)
        return 3
    print(f"watcher stopped for {profile}")
    return 0


def cmd_status(args) -> int:
    if _worker_session():
        return 3
    profile = _profile(args)
    if profile is None:
        return 2
    pid = running_pid(profile)
    print(f"watcher running for {profile} (pid {pid})" if pid else f"watcher not running for {profile}")
    print("notify: on" if notify_command(profile) else f"notify: off ({NOTIFY_OFF})")
    return 0 if pid else 3


def cmd_once(args) -> int:
    if _worker_session():
        return 3
    profile = _profile(args)
    if profile is None:
        return 2
    for a in step(profile, None, not args.no_tick):
        print(a)
    return 0


def cmd_run(args) -> int:
    profile = _profile(args)
    return 2 if profile is None else loop(profile, args.interval, not args.no_tick)


def register(sup_sub) -> None:
    watch = sup_sub.add_parser("watch", help="the detached watcher of a profile")
    sub = watch.add_subparsers(dest="watch_cmd", required=True)
    for name, func, help_ in (("start", cmd_start, "start the detached watcher"), ("stop", cmd_stop, "stop it"),
                              ("status", cmd_status, "is it running"), ("once", cmd_once, "one pass in the foreground")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--profile")
        if name in ("start", "once"):
            p.add_argument("--no-tick", action="store_true", help="never start a supervisor tick (trial arm A)")
        if name == "start":
            p.add_argument("--interval", type=float, default=30.0, help="seconds between passes (default 30)")
            p.add_argument("--no-notify", action="store_true",
                           help="start without a notify command: notices reach only the queue and `at sup status`")
        p.set_defaults(func=func)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="sup_watch")
    ap.add_argument("run")
    ap.add_argument("--profile")
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--no-tick", action="store_true")
    sys.exit(cmd_run(ap.parse_args()))
