"""`at sup ask|need|release|inbox|answer|grant|deny|queue|instruct|instructions|drop-instruction|level`: questions, leases and answers.

Worker side (task from --task or AGENTS_SUP_TASK, session from CLAUDE_CODE_SESSION_ID): `ask` queues a question
for the owner and `need` takes a lease or asks for it. Both set the worker row to `waiting` and print the last
line the worker ends its turn with, `WAITING supervisor: <Q-id or resource>`. An `ask --no-block` leaves the row as it
is and tells the worker to keep working, ending its turn on that line only when nothing else is left (never a polling
loop). An `ask` whose text (case and spaces ignored) is already open for the task adds nothing: it prints that
question's id and, when blocking, waits on it (one question, asked once). `inbox` shows the answers.
Supervisor and owner side: `answer` closes a question (first answer wins) and puts the answer in the task's
inbox; `grant` and `deny` settle a `need`; `queue` lists the owner's open questions. A row set to `stopped`
with `waiting_for` None is what the watcher wakes. Chat-only commands (`instruct`, `answer --owner`, and the ones in the
other parts: sup_guard.CHAT_COMMANDS but `pack`) call `require_chat()`: allowed in a plain shell, and in a Claude session only with
the chat token of that session (sup_guard.check_chat_token).

Trust model: a worker runs under the same uid as the state directory, so nothing here is a fence against a worker. The
checks stop the guarded supervisor (tick or chat) and honest mistakes: supervisor- and owner-side commands (`answer`,
`grant`, `deny`, `instruct`, `escalate`) refuse when AGENTS_SUP_TASK is set or the caller's session is a registered
worker of the profile, and chat-only ones also without a chat token. `touch.log` and `by: owner` are records, not proof.
`ask` and `need` never create a worker row: they update the row found by session id, else by task, else refuse (3).
`answer` without --owner takes worker questions only, and none marked for the owner. `escalate --q <Q-id>` makes no new entry: it marks the worker question
"for the owner" (fields `for_owner`, `note`), so the owner answers it once; answering either entry of an older linked pair
(an escalation with `q`) answers both. A worker's `ask --source` is kept as `evidence`: its source is always "worker".
`grant` on a resource another task holds is a queued grant: the permission is recorded, the worker stays `waiting` and the
watcher wakes it when the holder releases (sup_watch._free). A `deny` is a policy decision: it reaches the worker at once,
with its reason, whoever holds the resource. `need --cancel <res>` withdraws a need.
Exit codes: 0 ok, 2 usage, 3 refused. stdlib only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # run-guard.sh runs this file isolated (-I)
import lease
import sup_state as st
from grants import DEFAULT_OWNER_ONLY  # the one owner-item list

REFUSED = "at: sup: only the owner's chat may run this"
REFUSED_WORKER = "at: sup: a worker session may not run this"
REFUSED_TOPIC = "at: sup: a topic session may not run this"
DEFAULT_MINUTES = 30
GRANT_MAX_MINUTES = 120  # profile key grant_max_minutes overrides
MAX_MINUTES = 480  # profile key max_minutes overrides


def _err(msg: str, code: int = 3) -> int:
    print(f"at: sup: {msg}", file=sys.stderr)
    return code


def _profile(args):
    try:
        return st.current_profile(args.profile)
    except ValueError as e:
        raise _Usage(str(e))


class _Usage(Exception):
    pass


def _one(s, n: int = 300) -> str:
    """One line: whitespace collapsed, cut."""
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def require_chat() -> bool:
    """True for the owner at a plain shell or in the chat session that holds a valid token (sup_guard.check_chat_token).
    Every chat-only command of `at sup` calls this, from any part. Refused under AGENTS_SUP_TASK (a worker session) and
    in a process with AGENTS_SUPERVISOR but no session id. Not a fence against a worker: see the module docstring."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if st.helper_session():
        print(REFUSED, file=sys.stderr)
        return False
    if session is None and os.environ.get("AGENTS_SUPERVISOR"):
        print(f"{REFUSED}; this shell has AGENTS_SUPERVISOR set: run `unset AGENTS_SUPERVISOR` or use the owner's chat",
              file=sys.stderr)
        return False
    if session is None:
        return True
    import sup_guard
    if sup_guard.check_chat_token(session):
        return True
    print(REFUSED, file=sys.stderr)
    return False


def not_worker(profile: str) -> bool:
    """False in a worker or topic session (sup_state.helper_session) or when the caller's session is a registered worker
    of the profile."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if os.environ.get("AGENTS_SUP_TOPIC"):
        print(REFUSED_TOPIC, file=sys.stderr)
        return False
    if os.environ.get("AGENTS_SUP_TASK") or (sid and st.worker_for(profile, session=sid)):
        print(REFUSED_WORKER, file=sys.stderr)
        return False
    return True


def _run(fn, args, chat: bool = False, task: bool = False, sup: bool = False) -> int:
    """Resolve profile (and task for worker commands), refuse a worker for supervisor-side commands, check the chat
    token, then call fn under the lock."""
    try:
        profile = _profile(args)
        if profile is None:
            return _err("no profile: pass --profile or set AGENTS_SUPERVISOR", 2)
        tid = None
        if task and os.environ.get("AGENTS_SUP_TOPIC"):  # a topic is no worker: it may not ask or report for a task
            print(REFUSED_TOPIC, file=sys.stderr)
            return 3
        if task:
            sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
            mine = sid and st.worker_for(profile, session=sid)  # a registered worker's own row names its task: its env
            tid = (mine or {}).get("task") or getattr(args, "task", None) or os.environ.get("AGENTS_SUP_TASK")  # may be stale
            if not tid or not st.TASK.match(tid):
                return _err("no task: pass --task or set AGENTS_SUP_TASK (like TASK-12)", 2)
        if (sup or chat) and not not_worker(profile):
            return 3
        if chat and not require_chat():
            return 3
        if fn is _need and not args.cancel and args.resource and args.minutes is not None:
            import checkout_readiness
            import sup_workers
            try:
                sup_workers.recheck(profile, _worker_row(profile, tid) or {}, args.resource)
            except (checkout_readiness.NotReady, sup_workers.Refused) as e:
                return _err(str(e))
        with st.locked(profile):
            return fn(profile, tid, args)
    except _Usage as e:
        return _err(str(e), 2)
    except ValueError as e:
        return _err(str(e), 2)


def _worker_row(profile: str, task: str) -> dict | None:
    """The worker's row: by the caller's session id, else by task. Never created here."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    return (sid and st.worker_for(profile, session=sid)) or st.worker_for(profile, task=task)


def _set_row(profile: str, row: dict, **fields) -> None:
    st.set_worker(profile, row["session"], **fields)


def _wake(profile: str, task: str, waiting_for: str | None = None) -> None:
    """Mark the worker `stopped` so the watcher resumes it; only a worker waiting on this very thing."""
    row = st.worker_for(profile, task=task)
    if row and row.get("state") == "waiting" and (waiting_for is None or row.get("waiting_for") == waiting_for):
        st.set_worker(profile, row["session"], state="stopped", waiting_for=None)


def _no_row(task: str) -> int:
    return _err(f"no worker row for {task}: a worker started by `at sup start-worker` asks, nobody else")


# ---- worker side ---------------------------------------------------------------------------

def _ask(profile: str, task: str, a) -> int:
    row = _worker_row(profile, task)
    if row is None:
        return _no_row(task)
    blocking = not a.no_block
    worker = st.helper_session() == "a worker"  # a worker's --source is evidence, never an origin that makes it owner-only
    if worker and re.fullmatch(r"maintenance final hold [a-f0-9]{64}", a.question):
        old = next((q for q in st.queue(profile, open_only=False) if q.get("source") == "worker"
                    and q.get("task") == task and q.get("question") == a.question), None)
        if old:
            print(old["id"])
            if old.get("answer") is not None:
                print("This hold has an answer. Read it with: at sup inbox")
            elif old.get("blocking"):
                print(f"WAITING supervisor: {old['id']}")
            return 0
    same = next((q for q in st.queue(profile) if q.get("task") == task and q.get("source") != "sup"
                 and _one(q.get("question", ""), 2000).lower() == _one(a.question, 2000).lower()), None)
    if same:  # batching: an open question is re-surfaced, never asked again (no new entry, no new event)
        print(same["id"])
        print("already open: not asked again; it stays in the queue until answered")
        if blocking:
            if not same.get("blocking"):
                st.queue_mark(profile, same["id"], blocking=True)
            _set_row(profile, row, state="waiting", waiting_for=same["id"])
            print(f"WAITING supervisor: {same['id']}")
        return 0
    qid = st.queue_add(profile, task, a.question, a.option or [], a.recommend,
                       "worker" if worker else (a.source or "worker"), blocking)
    if worker and a.source:
        st.queue_mark(profile, qid, evidence=a.source)
    st.emit(profile, "ask", task=task, session=row["session"], q=qid, blocking=blocking)
    print(qid)
    if blocking:
        _set_row(profile, row, state="waiting", waiting_for=qid)
        print("next: end your turn with the last line below; when you wake, read the answer with: at sup inbox")
        print(f"WAITING supervisor: {qid}")
    else:
        print("next: keep working; the answer arrives in: at sup inbox. Never poll the inbox in a shell loop: when only this "
              f"answer is left to wait for, end your turn with the line `WAITING supervisor: {qid}`")
    return 0


def _cancel(profile: str, task: str, row: dict, res: str) -> int:
    """Withdraw a need the worker no longer has: an unused grant goes, a wait on it ends, `released` (cancelled) closes it."""
    grants = st.config(profile).get("grants") or {}
    if res in grants.get(task, []):
        left = {**grants, task: [r for r in grants[task] if r != res]}
        st.set_config(profile, grants={k: v for k, v in left.items() if v})
    if row.get("waiting_for") == res:
        _set_row(profile, row, state="running", waiting_for=None)
    st.emit(profile, "released", task=task, session=row["session"], resource=res, cancelled=True)
    print(f"cancelled: {res} (a lease you hold is released with: at sup release {res})")
    return 0


def _need(profile: str, task: str, a) -> int:
    row = _worker_row(profile, task)
    if row is None:
        return _no_row(task)
    if a.cancel:
        if a.resource:
            raise _Usage("give the resource once: at sup need --cancel <resource>")
        return _cancel(profile, task, row, a.cancel)
    if not a.resource or a.minutes is None:
        raise _Usage("usage: at sup need <resource> --minutes <n> | at sup need --cancel <resource>")
    res, cfg = a.resource, st.config(profile)
    if a.minutes > cfg.get("max_minutes", MAX_MINUTES):
        return _err(f"--minutes {a.minutes} is above the profile maximum {cfg.get('max_minutes', MAX_MINUTES)}", 2)
    grants = cfg.get("grants") or {}
    granted = res in (grants.get(task) or [])
    if res in cfg.get("auto", []) or granted:
        with lease.locked() as d:
            rec = lease.read(d, res)[0]
        # the holder may re-take its own lease (a renewal); lease.take refuses anyone else
        if (rec is None or lease.is_holder(rec)) and lease.take(res, a.minutes, task=task, reason=a.reason, restore=a.restore) == 0:
            if granted:
                left = [r for r in grants[task] if r != res]
                grants = {**grants, task: left}
                if not left:
                    del grants[task]
                st.set_config(profile, grants=grants)
            st.emit(profile, "granted", task=task, session=row["session"], resource=res, minutes=a.minutes, acquired=True)
            print(f"granted: {res} for {a.minutes} minutes")
            print(f"next: when you are done with it, run: at sup release {res}")
            return 0
    if row.get("waiting_for") != res or row.get("state") != "waiting":
        st.emit(profile, "need", task=task, session=row["session"], resource=res, minutes=a.minutes, reason=a.reason)
    _set_row(profile, row, state="waiting", waiting_for=res)
    print("next: end your turn with the last line below; when you wake, read the answer with: at sup inbox")
    print(f"WAITING supervisor: {res}")
    return 0


def _release(profile: str, task: str, a) -> int:
    with lease.locked() as d:
        rec = lease.read(d, a.resource)[0]
    if rec is None:
        print(f"not held: {a.resource}")
        return 0
    code = lease.release(a.resource)
    if code == 0:
        row = _worker_row(profile, task)
        st.emit(profile, "released", task=task, session=row["session"] if row else None, resource=a.resource)
        print(f"released: {a.resource}")
    return code


def _inbox(profile: str, task: str, a) -> int:
    if a.ack:
        if not st.inbox_ack(profile, task, a.ack):
            return _err(f"{task} has no inbox entry {a.ack}")
        print(f"acked: {a.ack}")
        return 0
    qs = {q["id"]: q for q in st.queue(profile, open_only=False)}
    for e in st.inbox(profile, task, unread_only=True):
        q = qs.get(e.get("q"))
        about = f" (answers {q['id']}: {_one(q['question'])})" if q else ""
        print(f"{e['id']} from {e['by']}: {_one(e['text'], 1000)}{about}")
        print(f"next: once read, run: at sup inbox --ack {e['id']}")
    return 0


# ---- supervisor and owner side -------------------------------------------------------------

def _answered_event(profile: str, qid: str) -> bool:
    return any(e.get("kind") == "answered" and e.get("q") == qid for e in st.events_since(profile, 0))


def _finished(profile: str, task: str | None) -> bool:
    """The task's row is done or the task landed: nobody reads an inbox for it any more."""
    if not task:
        return False
    row = st.worker_for(profile, task=task)
    return bool(row and row.get("state") == "done") or any(
        e.get("kind") == "landed" and e.get("task") == task for e in st.events_since(profile, 0))


def _close_linked(profile: str, qid: str, by: str) -> None:
    """Open escalation entries about worker question `qid` close with it; they get no inbox entry."""
    for r in st.queue(profile):
        if r.get("q") == qid and r.get("source") != "worker":
            st.queue_close(profile, r["id"], f"answered in {qid}", by)


def _override(profile: str, q: dict, text: str, live: bool) -> int:
    """The owner answers a question the supervisor (or the watcher) already answered: the owner's text replaces that
    answer in the queue, keeping the old one under `overridden`, reaches the worker as a new inbox entry, and wakes it
    when it waits on that question. A stopped worker is named so the owner can start it."""
    qid, task = q["id"], q.get("task")
    st.queue_mark(profile, qid, answer=text, by="owner", answered=st.now(), overridden=q.get("answer"))
    if task and live:
        st.inbox_add(profile, task, f"Owner ruling, replaces the earlier answer to {qid}: {text}", by="owner", q=qid)
        _wake(profile, task, qid)
    st.emit(profile, "answered", task=task, q=qid, by="owner", override=True)
    st.touch(profile, f"answer {qid}")
    print(f"answered: {qid} by owner (replaces the answer by {q.get('by') or 'sup'})")
    row = st.worker_for(profile, task=task) if task else None
    if task and live and (row is None or row.get("state") in ("done", "dead")):
        print(f"{task} has no live worker: start one with `at sup start-worker {task}`; it reads this ruling first")
    return 0


def _answer(profile: str, _task, a) -> int:
    """The inbox entry comes first and the close second, so a kill between them leaves a question that a rerun finishes:
    the entry already written decides the text (the first answer wins). Without --owner only a worker question may be
    answered; the owner answering an escalation that names a worker question (`escalate --q`) answers that question."""
    by = "owner" if a.owner else "sup"
    rows = st.queue(profile, open_only=False)
    q = next((r for r in rows if r.get("id") == a.qid), None)
    if q is None:
        return _err(f"no question {a.qid}")
    if q.get("source") != "worker" and not a.owner:
        return _err(f"{a.qid} is an entry from {q.get('source')}, not a worker question: only the owner answers it")
    if q.get("for_owner") and q.get("answer") is None and not a.owner:
        return _err(f"{a.qid} is marked for the owner (escalated): only the owner answers it")
    asked = a.qid
    if q.get("source") != "worker" and q.get("q") and q.get("answer") is None:
        target = next((r for r in rows if r.get("id") == q["q"]), None)
        if target is not None and target.get("answer") is None and target.get("source") == "worker":
            asked, q = target["id"], target  # delivered as the answer to the worker question; the entry closes with it
    task = q.get("task")
    live = not _finished(profile, task)
    prior = next((e for e in st.inbox(profile, task) if e.get("q") == asked), None) if task else None
    text = prior["text"] if prior else a.text
    closed = q.get("answer") is not None
    if closed and a.owner and q.get("by") != "owner":
        return _override(profile, q, a.text, live)
    if closed and (q["answer"] != text or _answered_event(profile, asked)):
        return _err(f"{asked} is already answered")
    if task and live and prior is None:
        st.inbox_add(profile, task, text, by=by, q=asked)
    if not closed:
        st.queue_close(profile, asked, text, by)
    _close_linked(profile, asked, by)
    if task and live:
        _wake(profile, task, asked)
    st.emit(profile, "answered", task=task, q=asked, by=by)
    if a.owner:
        st.touch(profile, f"answer {a.qid}")
    print(f"answered: {asked} by {by}" + (f" (from {a.qid})" if asked != a.qid else ""))
    return 0


def _minutes_asked(profile: str, task: str, res: str) -> int:
    for e in reversed(st.events_since(profile, 0)):
        if e.get("kind") == "need" and e.get("task") == task and e.get("resource") == res:
            return int(e.get("minutes") or DEFAULT_MINUTES)
    return DEFAULT_MINUTES


def _holder(res: str, task: str) -> str | None:
    """Who holds `res` when it is not free and not held by `task` itself: the holder's task, else "another session"."""
    with lease.locked() as d:
        rec, state = lease.read(d, res)
    if state == "free" or rec is None or rec.get("task") == task:
        return None
    return rec["task"] if isinstance(rec.get("task"), str) and st.TASK.match(rec["task"]) else "another session"


def _grant(profile: str, _task, a) -> int:
    """A grant for a resource another task holds is queued: recorded, no wake; the watcher wakes the worker on the release."""
    task, res = a.task_id, a.resource
    row = st.worker_for(profile, task=task)
    if not row or row.get("state") != "waiting" or row.get("waiting_for") != res:
        return _err(f"{task} is not waiting for {res}: a grant answers a `need`")
    cfg = st.config(profile)  # never above max_minutes: the worker's next `need` would refuse that length
    cap = min(cfg.get("grant_max_minutes", GRANT_MAX_MINUTES), cfg.get("max_minutes", MAX_MINUTES))
    if a.minutes is not None and not 0 < a.minutes <= cap:
        return _err(f"--minutes {a.minutes} must be between 1 and {cap} (the lower of grant_max_minutes and max_minutes)")
    grants = st.config(profile).get("grants") or {}
    if res not in grants.get(task, []):
        st.set_config(profile, grants={**grants, task: [*grants.get(task, []), res]})
    mins = a.minutes if a.minutes is not None else _minutes_asked(profile, task, res)
    holder = _holder(res, task)
    if holder:
        if res not in grants.get(task, []):
            st.emit(profile, "granted", task=task, resource=res, minutes=mins, queued=True)
        print(f"queued: {res} is held by {holder}; {task} stays waiting and is woken when it is released")
        return 0
    st.inbox_add(profile, task, f'granted: run "at sup need {res} --minutes {mins}" again now', by="sup", resource=res)
    _wake(profile, task, res)
    st.emit(profile, "granted", task=task, resource=res, minutes=mins)
    print(f"granted: {res} to {task}")
    return 0


def _deny(profile: str, _task, a) -> int:
    grants = st.config(profile).get("grants") or {}
    if a.resource in grants.get(a.task_id, []):  # a grant not yet used is withdrawn
        left = {**grants, a.task_id: [r for r in grants[a.task_id] if r != a.resource]}
        st.set_config(profile, grants={k: v for k, v in left.items() if v})
    st.inbox_add(profile, a.task_id, f"denied: {a.resource}: {a.reason}", by="sup", resource=a.resource)
    _wake(profile, a.task_id, a.resource)
    st.emit(profile, "denied", task=a.task_id, resource=a.resource, reason=a.reason)
    print(f"denied: {a.resource} to {a.task_id}")
    return 0


def _age(ts: str) -> str:
    try:
        secs = max(0, int(time.time() - datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").timestamp()))
    except (ValueError, TypeError):
        return "?"
    return f"{secs // 86400}d" if secs >= 86400 else f"{secs // 3600}h" if secs >= 3600 else f"{secs // 60}m"


def _queue(profile: str, _task, a) -> int:
    rows = st.queue(profile, open_only=not a.all)
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return 0
    ids = {r["id"] for r in rows}
    for r in rows:
        if r.get("source") != "worker" and r.get("q") in ids and r.get("answer") is None:
            continue  # an older escalation of a listed worker question: one row per question, the owner answers either
        line = f"{r['id']} {r.get('task') or '-'} [{_age(r.get('ts', ''))}] worker text: {_one(r['question'])}"
        if r.get("options"):
            line += " | options: " + "; ".join(_one(o, 100) for o in r["options"])
        if r.get("recommendation"):
            line += f" | recommend: {_one(r['recommendation'])}"
        line += f" | source: {_one(r.get('source'), 60)}"
        if r.get("evidence"):
            line += f" | evidence: {_one(r['evidence'], 100)}"
        linked = [x for x in rows if x.get("q") == r["id"] and x.get("source") != "worker" and x.get("answer") is None]
        if r.get("answer") is None and (r.get("for_owner") or linked):
            line += f" | FOR THE OWNER: {_one(r.get('note') or (linked[0]['question'] if linked else ''), 200)}"
        if r.get("answer") is not None:
            line += f" | answered by {r.get('by')}: {_one(r['answer'])}"
        print(line)
    return 0


DATA_LOSS_ONLY = "Owner only: anything that loses data or evidence"  # grants.owner_only_match: `data-loss: <path or command>`
MERGE_WORD = re.compile(r"[\W_]*(code-repo )?merge\b", re.I)
CODE_MERGE = re.compile(r"[\W_]*code-repo merge\b", re.I)


def owner_only_line(hub, task: str | None) -> str:
    """The `Owner only:` line of the task's `### Unattended run` section in the hub, a child inheriting its parent's
    (sup.unattended, which follows Parent, as run-guard.sh's unattended_owner_only does), else DEFAULT_OWNER_ONLY; also
    for no task or an unreadable file."""
    import sup
    found = sorted((Path(hub) / sup.TODOS).glob(f"{task}-*.md")) if hub and task else []
    try:
        sec = sup.unattended(found[0]) if found else []
    except (OSError, ValueError):
        sec = []
    return next((ln for ln in sec if re.match(r"[^a-z0-9]*owner only[^a-z0-9]*:", ln.lower())), DEFAULT_OWNER_ONLY)


def cap_reached(profile: str, hub, task: str | None) -> bool:
    """True when the task's run state, in its worker's checkout or in the hub, says no further review gate is given."""
    if not task or not st.TASK.fullmatch(task):
        return False
    worker = st.worker_for(profile, task=task) or {}
    for repo in (worker.get("cwd"), hub):
        state = Path(repo) / "docs/tasks_manager/_runs" / task / "state.md" if repo else None
        try:
            if not state or not state.is_file():  # a FIFO would hang the caller under the profile lock
                continue
            with state.open("rb") as f:
                text = f.read(1 << 20).decode(errors="replace")
        except OSError:
            continue
        if re.search(r"^Note: review cap reached:", text, re.M):
            return True
    return False


def escalation_refused(profile: str, task: str | None, text: str) -> str | None:
    """Why the task's autonomy level keeps this escalation from the owner, or None. `strict` escalates anything;
    `decide` only a whole `Owner only:` item, a tool owner act (grants.owner_acts: no new gate, a review cap only with
    its note) or `data-loss: <path or command>`; `full` only the act and data-loss ones. A merge is never escalated at these levels (D7). Level lookup failing reads as `strict`."""
    import grants
    try:
        hub = st.hub(profile)
    except ValueError:
        return None
    lvl = grants.level(hub, task, profile=profile)
    if lvl == "strict":
        return None
    hint = (f"decide it yourself: at sup answer <Q-id> 'Decision: <choice>, because <reason> (level {lvl})'. The owner "
            f"can still be asked directly in the chat, or set `autonomy strict` for the task")
    merge = (f"at level {lvl} a merge is never escalated: `at pr merge` already told the owner of a refused code PR, "
             f"and the dependent work goes on stacked on its branch; {hint}")
    if CODE_MERGE.match(text):  # the default line's "code-repo merge (unless granted)": the agent does not merge, no stop
        return merge
    acts = grants.owner_acts(False, cap_reached(profile, hub, task))
    if grants.armed_owner_match(text, [DATA_LOSS_ONLY], acts, ()):
        return None
    if lvl == "decide" and grants.armed_owner_match(text, [owner_only_line(hub, task)], acts, ()):
        return None  # before the merge word: an item such as "merge conflicts in <path>" still escalates
    if MERGE_WORD.match(text):
        return merge
    keeps = "a whole `Owner only:` item (`<item>: <details>`) or " if lvl == "decide" else ""
    return f"at level {lvl} the owner keeps only {keeps}`data-loss: <path or command>`; {hint}"


def _level(a) -> int:
    """Print the task's autonomy level (`level <strict|decide|full>`, as escalation_refused reads it) and the `Owner
    only:` line its stops are held to (owner_only_line). Read-only: no lock and no task state written (st.hub may add
    the profile's packs/ and inbox/ dirs); a profile with no state here is refused (2). run-guard.sh reads it for a
    supervised worker's `Run: BLOCKED`."""
    import grants
    try:
        profile = _profile(a)
        if profile is None or not st.profile_dir(profile, create=False).is_dir():
            return _err("no profile state: pass --profile or set AGENTS_SUPERVISOR", 2)
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
        mine = sid and st.worker_for(profile, session=sid)
        tid = (mine or {}).get("task") or a.task or os.environ.get("AGENTS_SUP_TASK")
        if not tid or not st.TASK.match(tid):
            return _err("no task: pass --task or set AGENTS_SUP_TASK (like TASK-12)", 2)
        hub = st.hub(profile)
    except (_Usage, ValueError) as e:
        return _err(str(e), 2)
    print(f"level {grants.level(hub, tid, profile=profile)}")
    print(owner_only_line(hub, tid))
    return 0


def maintenance_hold(profile, link, text):
    """Recognize the driver's committed final hold for the registered worker's original question."""
    match = re.fullmatch(r"maintenance final hold ([a-f0-9]{64})", text)
    if not match or not link or link.get("question") != text:
        return None
    task = link["task"]
    worker = st.worker_for(profile, task=task)
    if not st.TASK.fullmatch(task) or not worker or not worker.get("cwd"):
        return None
    import grants
    import review_policy
    checkout = Path(worker["cwd"])
    key = grants.repo_key(checkout)
    if not key or key != grants.repo_key(st.hub(profile)):
        return None
    run = f"docs/tasks_manager/_runs/{task}"
    try:
        # Read both committed blobs at one revision. A stale or edited question cannot set the disposition.
        head = review_policy.revision(checkout, "HEAD")
        outcome = json.loads(review_policy.git(checkout, "show", f"{head}:{run}/final-outcome.json"))
        state = review_policy.git(checkout, "show", f"{head}:{run}/state.md").decode().splitlines()
        if (f"task: {task}" not in state or not any(f"maintenance_providers: {scope} codex/claude" in state
                for scope in ("translation", "documentation")) or not isinstance(outcome, dict)
                or outcome.get("hold_id", outcome.get("identity")) != match[1]
                or outcome.get("status") not in ("blocked", "exhausted")
                or not outcome.get("maintenance_hold")):
            return None
    except (OSError, ValueError):
        return None
    return (f"{task} recorded final repair {outcome['status']}. Review {run}/final-review-peer.md and choose a "
            "bounded change of approach or defer the task.")


def _escalate(profile: str, _task, a) -> int:
    """With `--q`: no new entry; the worker question is marked for the owner (a second call keeps the first note) and
    its id printed. Without it: one open entry per task and identical text; a second call prints the first one's id.
    A blocking escalation tells the owner once with `at notify`; a failing notify is not an error. At level decide or
    full an escalation outside the level's list is refused (escalation_refused)."""
    rows = st.queue(profile, open_only=False)
    task = a.task
    link = None
    if a.q:
        link = next((r for r in rows if r.get("id") == a.q and r.get("source") == "worker"), None)
        if link is None:
            return _err(f"{a.q} is not a worker question")
        if task is not None and link.get("task") != task:
            return _err(f"{a.q} belongs to {link.get('task')}, not {task}")
        if link.get("answer") is not None:
            return _err(f"{a.q} is already answered")
        task = link.get("task")
    if held := maintenance_hold(profile, link, a.text):
        a.text = held
    elif why := escalation_refused(profile, task, a.text):
        return _err(f"refused: {why}")
    if a.q:
        print(a.q)
        if link.get("for_owner"):
            return 0
        st.queue_mark(profile, a.q, for_owner=True, note=a.text, escalated=st.now())
        if a.blocking or link.get("blocking"):
            import sup_watch  # the watcher's own notify call; its failure is not ours
            sup_watch.notify(profile, f"{profile}: {a.q} {link.get('task') or '-'} needs you: {_one(a.text, 150)}")
        return 0
    old = next((r for r in rows if r.get("source") == "sup" and r.get("answer") is None and r.get("task") == task
                and r.get("question") == a.text), None)
    if old:
        print(old["id"])
        return 0
    qid = st.queue_add(profile, task, a.text, source="sup", blocking=a.blocking)
    print(qid)
    if a.blocking:
        import sup_watch  # the watcher's own notify call; its failure is not ours
        sup_watch.notify(profile, f"{profile}: {_one(a.text, 150)}")
    return 0


def _instruct(profile: str, _task, a) -> int:
    import grants
    st.instruct(profile, a.text)
    st.touch(profile, "instruct")
    print("instruction recorded")
    level = grants.level(st.config(profile).get("hub") or Path.cwd(), profile=profile)
    print(f"Profile decision level: {level}. "
          "Task and pack grants take precedence. Check a task with at sup level --task <TASK-ID>.")
    return 0


def _instructions(profile: str, _task, a) -> int:
    n = 0
    for line in st.instructions(profile).splitlines():
        if line.startswith("- "):
            n += 1
            print(f"{n}. {line[2:]}")
        elif line.strip():
            print(line)
    return 0


def _drop_instruction(profile: str, _task, a) -> int:
    """Remove one standing instruction by its number in `at sup instructions`; the owner's chat only."""
    gone = st.drop_instruction(profile, a.n)
    if gone is None:
        return _err(f"no instruction {a.n}: `at sup instructions` numbers them")
    st.touch(profile, f"drop-instruction {a.n}")
    print(f"removed: {gone[2:] if gone.startswith('- ') else gone}")
    return 0


# ---- argparse ------------------------------------------------------------------------------

def _pattern(rx, what):
    def conv(v: str) -> str:
        if not rx.match(v):
            raise argparse.ArgumentTypeError(f"{what} {v!r} is not valid")
        return v
    return conv


def _text(v: str) -> str:
    if not v.strip():
        raise argparse.ArgumentTypeError("text must not be empty")
    return v


def _minutes(v: str):
    f = lease.ttl_arg(v)
    return int(f) if f == int(f) else f


def register(sup_sub) -> None:
    res, qid, task_id = _pattern(st.RES, "resource"), _pattern(st.QID, "question id"), _pattern(st.TASK, "task ID")

    def add(name, fn, **kw):
        p = sup_sub.add_parser(name, help=fn.__doc__)
        p.add_argument("--profile")
        p.set_defaults(func=lambda a, f=fn: _run(f, a, **kw))
        return p

    def worker(name, fn):
        p = add(name, fn, task=True)
        p.add_argument("--task", type=task_id, help="task ID (default: AGENTS_SUP_TASK)")
        return p

    p = worker("ask", _ask)
    p.add_argument("question", type=_text)
    p.add_argument("--option", action="append")
    p.add_argument("--recommend")
    p.add_argument("--source", help="where the question comes from, not evidence paths; a worker's source is always "
                                    "'worker' and this value is kept as its evidence")
    p.add_argument("--no-block", action="store_true")
    p = worker("need", _need)
    p.add_argument("resource", type=res, nargs="?")
    p.add_argument("--minutes", type=_minutes, help="how long you need it (required, except with --cancel)")
    p.add_argument("--cancel", type=res, metavar="RES", help="withdraw a need you no longer have")
    p.add_argument("--reason")
    p.add_argument("--restore", action="store_true")
    worker("release", _release).add_argument("resource", type=res)
    worker("inbox", _inbox).add_argument("--ack", metavar="A-ID")

    p = add("answer", _answer, sup=True)
    p.add_argument("qid", metavar="Q-id", type=qid)
    p.add_argument("text", type=_text)
    p.add_argument("--owner", action="store_true")
    p.set_defaults(func=lambda a: _run(_answer, a, chat=a.owner, sup=True))
    p = add("grant", _grant, sup=True)
    p.add_argument("task_id", metavar="TASK-ID", type=task_id)
    p.add_argument("resource", type=res)
    p.add_argument("--minutes", type=int, help="the length the owner decided (default: what the need asked; capped by "
                                              "profile keys grant_max_minutes, default 120, and max_minutes)")
    p = add("deny", _deny, sup=True)
    p.add_argument("task_id", metavar="TASK-ID", type=task_id)
    p.add_argument("resource", type=res)
    p.add_argument("reason")
    p = add("queue", _queue)
    p.add_argument("--all", action="store_true")
    p.add_argument("--json", action="store_true")
    p = add("escalate", _escalate, sup=True)
    p.add_argument("text", type=_text)
    p.add_argument("--task", type=task_id)
    p.add_argument("--blocking", action="store_true")
    p.add_argument("--q", type=qid, help="the worker question to mark for the owner (no new entry)")
    add("instruct", _instruct, chat=True).add_argument("text", type=_text)
    add("instructions", _instructions)
    add("drop-instruction", _drop_instruction, chat=True).add_argument("n", type=int, metavar="N")
    p = sup_sub.add_parser("level", help=_level.__doc__)
    p.add_argument("--profile")
    p.add_argument("--task", type=task_id, help="task ID (default: AGENTS_SUP_TASK)")
    p.set_defaults(func=_level)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="at sup")
    register(ap.add_subparsers(dest="cmd", required=True))
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
