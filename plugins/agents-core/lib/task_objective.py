"""Finite gate allowances and explicit continuation of a previously blocked objective."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


class ObjectiveError(ValueError):
    pass


def atomic_text(path, value):
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        temporary = out.name
        try:
            out.write(value)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            os.unlink(temporary)
            raise
    os.replace(temporary, path)


def write_json(path, value):
    atomic_text(path, json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_json(path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ObjectiveError(f"unreadable gate record {path}: {exc}") from exc


@contextlib.contextmanager
def locked(directory, nonblocking=False):
    """Lock a stable directory inode; unlinking a stale pid marker cannot split ownership."""
    directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
        yield
    finally:
        os.close(fd)


def store(repo, task=None):
    if task is None or re.fullmatch(r"[A-Z][A-Z0-9]*-[0-9]+", task):
        return repo / "docs/tasks_manager/_objectives"
    plans = repo / "docs/_plans"
    if re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", task) and (plans / (task + ".md")).is_file():
        return plans / "_runs/_objectives"
    raise ObjectiveError(f"expected a task ID or existing docs/_plans/<slug>.md, got {task!r}")


def validate_id(task):
    if not re.fullmatch(r"[A-Z][A-Z0-9]*-[0-9]+", task):
        raise ObjectiveError(f"invalid task ID {task!r}")
    return task


def locate(repo, task):
    directory = store(repo, task)
    path = directory / (task + ".json")
    record = read_json(path, {})
    if "objective" in record:
        owner = record["objective"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", owner):
            raise ObjectiveError(f"invalid objective reference in {path}")
        path = directory / (owner + ".json")
        record = read_json(path)
        if not record:
            raise ObjectiveError(f"missing linked objective {path}")
    return path, record or {"active": task, "gates": {}, "history": []}


def allowance(repo, task, gate, limit):
    path, record = locate(repo, task)
    if record["active"] != task:
        raise ObjectiveError(f"{task} continued as {record['active']}; use its active successor")
    current = record["gates"].get(gate, {})
    cap = min(limit, current.get("limit", limit)) + sum(x["extra"] for x in current.get("extensions", []))
    used = len(current.get("waves", []))
    history = current.get("blocking_history", [])
    # One round past the cap at a time: only once the last wave was reviewed, the count is converging, the ceiling
    # has room and the run may decide (level decide or full). `limit` 0 means no repairs at all, and a caller's limit
    # below the policy cap (`--max-rounds`) is final.
    if (limit > 0 and limit >= current.get("policy_cap", limit) and cap <= used < current.get("ceiling", 0) and not current.get("exhausted")
            and history and history[-1][0] == used and converging([count for _, count in history])):
        import grants
        if grants.level(repo, task) in ("decide", "full"):
            cap = used + 1
    return cap, used


def is_exhausted(repo, task, gate):
    return locate(repo, task)[1]["gates"].get(gate, {}).get("exhausted", False)


def exhaust(repo, task, gate, limit):
    with locked(store(repo, task)):
        path, record = locate(repo, task)
        record["gates"].setdefault(gate, {"limit": limit, "waves": []})["exhausted"] = True
        write_json(path, record)


def note_blocking(repo, task, gate, limit, wave, count, ceiling, policy_cap=None):
    """Record how many blocking findings the review at `wave` left, and the gate's repair ceiling.
    A resumed review of the same wave replaces its entry, so a retry never fakes progress."""
    with locked(store(repo, task)):
        path, record = locate(repo, task)
        g = record["gates"].setdefault(gate, {"limit": limit, "waves": []})
        history = [entry for entry in g.get("blocking_history", []) if entry[0] != wave]
        g["blocking_history"] = sorted(history + [[wave, count]])
        g["ceiling"] = ceiling
        if policy_cap is not None:
            g["policy_cap"] = policy_cap
        write_json(path, record)


def blocking_history(repo, task, gate):
    """Blocking-finding counts in wave order: [4, 1, 0] reads "4 after the first review, then 1, then 0"."""
    return [count for _, count in locate(repo, task)[1]["gates"].get(gate, {}).get("blocking_history", [])]


def converging(history):
    """The blocking count reached a new minimum within the last two rounds: 10, 6, 3, 3 goes on; 3, 3, 3 stops."""
    return len(history) >= 2 and history.index(min(history)) >= max(1, len(history) - 2)


def supervisor_extension(repo, task, gate, g, extra, by):
    """A supervisor (`--authorized-by supervisor:<profile>`) may extend only at level decide or full, only while
    the blocking set shrinks, and never past the gate's repair ceiling. Returns the `Decision:` line it records."""
    import grants
    profile = by.split(":", 1)[1].strip()
    if not grants.NAME.fullmatch(profile):
        raise ObjectiveError(f"invalid supervisor profile {profile!r}")
    level = grants.level(repo, task, profile=profile)
    if level not in ("decide", "full"):
        raise ObjectiveError(f"supervisor extension needs level decide or full (have {level}); ask the owner")
    history = [count for _, count in g.get("blocking_history", [])]
    if not converging(history):
        trail = "→".join(map(str, history)) or "none recorded"
        raise ObjectiveError(f"blocking findings are not shrinking ({trail}); the owner decides a further repair")
    ceiling = g.get("ceiling")
    total = g["limit"] + sum(x["extra"] for x in g.get("extensions", [])) + extra
    if ceiling is None or total > ceiling:
        raise ObjectiveError(f"{gate} would allow {total} repairs, past its repair ceiling {ceiling}; ask the owner")
    return f"Decision: {gate} extended by {extra} repair(s) by {by} — blocking {'→'.join(map(str, history))}; ceiling {ceiling}"


def reserve(repo, task, gate, limit, key):
    """Reserve before launching a repair. Retrying an existing reservation never creates a wave."""
    with locked(store(repo, task)):
        path, record = locate(repo, task)
        cap, used = allowance(repo, task, gate, limit)
        g = record["gates"].setdefault(gate, {"limit": limit, "waves": []})
        if any("report" not in reservation for reservation in g.get("native", {}).values()):
            raise ObjectiveError(f"{gate} has an unresolved native repair; recover its receipt before scripted dispatch")
        if key in g["waves"]:
            return g["waves"].index(key) + 1
        if used >= cap:
            raise ObjectiveError(f"{gate} exhausted ({used}/{cap}); inspect findings and authorize a scoped extension if needed")
        g["waves"].append(key)
        write_json(path, record)
        return used + 1


def run_dir(repo, task):
    directory = store(repo, task)
    if directory.parent.name == "_runs":
        return directory.parent / task
    return directory.parent / "_runs" / task


def pending_native(record):
    return next(((gate, key) for gate, data in record["gates"].items()
                 for key, call in data.get("native", {}).items() if "report" not in call), None)


def native_repair(repo, args, path, record):
    """Reserve and settle writable calls using the same gate and wave list as the driver."""
    import review_policy
    if not re.fullmatch(r"(phase-[1-9][0-9]*|final)", args.gate) or not args.key.strip():
        raise ObjectiveError("repair needs gate phase-N or final and a stable --key")
    g = record["gates"].get(args.gate, {})
    calls = g.get("native", {})
    old = calls.get(args.key)
    run = run_dir(repo, args.task)
    if args.action == "finish":
        if not old:
            raise ObjectiveError("no matching native repair reservation")
        report = args.report.resolve()
        source_run = run.parent / old["task"]
        if not report.is_relative_to(source_run.resolve()) or not report.is_file():
            raise ObjectiveError(f"save the worker reply inside {source_run}")
        body = report.read_bytes()
        status = re.findall(rb"^#+ Status: (DONE|DONE_WITH_CONCERNS|BLOCKED|NEEDS_CONTEXT)\s*$", body, re.M)
        if len(status) != 1:
            raise ObjectiveError("repair report needs one explicit worker status")
        result = dict(report=str(report.relative_to(repo.resolve())), sha256=hashlib.sha256(body).hexdigest(),
                      status=status[0].decode())
        if "report" in old and any(old[k] != value for k, value in result.items()):
            raise ObjectiveError("repair already has a different result")
        old.update(result)
        write_json(path, record)
        print(json.dumps(old))
        return 0
    if pending := pending_native(record):
        print(f"{pending[0]} repair {pending[1]!r} is unresolved; recover its worker reply with 'at task objective finish'")
        return 4
    if old:
        report = repo / old["report"]
        if not report.is_file() or hashlib.sha256(report.read_bytes()).hexdigest() != old["sha256"]:
            raise ObjectiveError(f"saved repair result changed; reconcile {report} without redispatch")
        print(json.dumps(old))
        return 3
    code = args.code_repo or repo
    gate = "phase" if args.gate.startswith("phase-") else "final"
    try:
        paths = None
        if args.paths is not None:
            review_policy.revision(code, args.code_rev)  # refuses an option-like value before any git diff reads it
            if Path(code).resolve() != repo.resolve():
                review_policy.revision(repo, args.hub_rev)
            paths = [*args.paths, *review_policy.changed_paths(code, args.code_rev)]
            if Path(code).resolve() != repo.resolve():
                paths.extend(review_policy.changed_paths(repo, args.hub_rev))
        decision = review_policy.resolve(code, repo, code_rev=args.code_rev, hub_rev=args.hub_rev,
                                         gate=gate, paths=paths, caller=args.caller)
    except review_policy.PolicyError as exc:
        raise ObjectiveError(str(exc)) from exc
    if decision["blockers"]:
        raise ObjectiveError("; ".join(decision["blockers"]))
    limit = decision["fix_cap"]
    if args.limit is not None:
        if args.limit < 0:
            raise ObjectiveError("repair limit must be nonnegative")
        limit = min(limit, args.limit)
    available, used = allowance(repo, args.task, args.gate, limit)
    if used >= available or g.get("exhausted"):
        if args.gate not in record["gates"]:
            record["gates"][args.gate] = {"limit": limit, "waves": []}
            write_json(path, record)
        raise ObjectiveError(f"{args.gate} exhausted ({used}/{available}); inspect the findings and authorize a scoped extension if needed")
    if any(read_json(receipt).get("status") in ("reserved", "failed") for receipt in
           (run / args.gate / "dispatches").glob("*.json")):
        raise ObjectiveError("an unresolved scripted dispatch needs reconciliation first")
    g = record["gates"].setdefault(args.gate, {"limit": limit, "waves": []})
    wave = {"wave": used + 1, "key": args.key, "task": args.task, "policy": decision["fingerprint"]}
    g["waves"].append("native/" + args.key)
    g.setdefault("native", {})[args.key] = wave
    write_json(path, record)
    print(json.dumps(wave))
    return 0


def main(argv, repo):
    parser = argparse.ArgumentParser(prog="at task objective")
    subs = parser.add_subparsers(dest="action", required=True)
    def sub(name):
        p = subs.add_parser(name)
        p.add_argument("task")
        return p
    sub("status")
    link = sub("link")
    link.add_argument("predecessor")
    link.add_argument("--reason", required=True)
    add = sub("extend")
    add.add_argument("--gate", required=True)
    add.add_argument("--extra", type=int, required=True)
    add.add_argument("--authorized-by", required=True)
    add.add_argument("--reason", required=True)
    critique = sub("critique")
    critique.add_argument("--scope", required=True)
    critique.add_argument("--plan", type=Path, required=True)
    verdict = sub("verdict")
    verdict.add_argument("--scope", required=True)
    verdict.add_argument("--verdict", required=True, choices=["PROCEED", "REVISE", "BLOCKED"])
    verdict.add_argument("--ruling", required=True)
    start = sub("reserve")
    start.add_argument("--from", dest="caller", choices=["claude", "codex"], required=True)
    start.add_argument("--code-repo", type=Path)
    start.add_argument("--code-rev", required=True)
    start.add_argument("--hub-rev", required=True)
    start.add_argument("--path", action="append", dest="paths")
    start.add_argument("--limit", type=int)
    finish = sub("finish")
    finish.add_argument("--report", type=Path, required=True)
    for action in (start, finish):
        action.add_argument("--gate", required=True)
        action.add_argument("--key", required=True)
    resolve = sub("reconcile")
    resolve.add_argument("--receipt", required=True, help="ID of the reserved dispatch under the task run")
    resolve.add_argument("--report", type=Path, required=True, help="recovered, independently verified worker reply")
    resolve.add_argument("--authorized-by", required=True)
    resolve.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "reconcile":
            return reconcile(repo, args)
        directory = store(repo, args.task)
        if args.action == "link" and store(repo, args.predecessor) != directory:
            raise ObjectiveError("link objectives within the same plan or task store")
        run_lock = locked(run_dir(repo, args.task), nonblocking=True) if args.action in ("reserve", "finish") else contextlib.nullcontext()
        with run_lock, locked(directory):
            path, record = locate(repo, args.task)
            if args.action == "status":
                print(json.dumps(record, indent=2))
                return 0
            if args.action == "link":
                if not args.reason.strip() or args.task == args.predecessor or path.exists():
                    raise ObjectiveError("successor already has an objective; retain that history or select a fresh successor ID")
                path, record = locate(repo, args.predecessor)
                if record["active"] == args.task and record["history"][-1]["predecessor"] == args.predecessor:
                    # Recover the small interval between the owning record and its successor pointer.
                    write_json(directory / (args.task + ".json"), {"objective": path.stem})
                    return 0
                if record["active"] != args.predecessor:
                    raise ObjectiveError(f"active successor is {record['active']}")
                record["active"] = args.task
                state = run_dir(repo, args.predecessor) / "state.md"
                reports = sorted((repo / "docs/tasks_manager/_reports").glob("*-" + args.predecessor + ".md"))
                archived = sorted((repo / "docs/tasks_manager/_todos_archived").glob(args.predecessor + "-*.md"))
                evidence = next((p for p in (state, *archived, *reversed(reports)) if p.is_file()), state)
                rulings = [s for s in evidence.read_text().splitlines() if s.lstrip("- ").startswith(("Ruling:", "Decision:"))] if evidence.is_file() else []
                record["history"].append({"predecessor": args.predecessor, "successor": args.task, "reason": args.reason, "rulings": rulings})
                # Write the owning record first. A crash leaves the predecessor frozen.
                write_json(path, record)
                write_json(directory / (args.task + ".json"), {"objective": path.stem})
                print(path)
                return 0
            if record["active"] != args.task:
                raise ObjectiveError(f"{args.task} continued as {record['active']}")
            if args.action in ("reserve", "finish"):
                return native_repair(repo, args, path, record)
            if args.action == "extend":
                g = record["gates"].get(args.gate)
                if not g or args.extra < 1 or not args.authorized_by.strip() or not args.reason.strip():
                    raise ObjectiveError("extension needs an existing gate, a positive allowance, an authorizer and a reason")
                ext = {"by": args.authorized_by, "reason": args.reason, "extra": args.extra}
                extensions = g.setdefault("extensions", [])
                if not any({k: e.get(k) for k in ext} == ext for e in extensions):  # a repeated call is a no-op
                    if args.authorized_by.startswith("supervisor:"):
                        ext["decision"] = supervisor_extension(repo, args.task, args.gate, g, args.extra, args.authorized_by)
                        print(ext["decision"])
                    extensions.append(ext)
                    g.pop("exhausted", None)
            else:
                g = record["gates"].setdefault("plan/" + args.scope, {"limit": 2, "waves": [], "critiques": []})
                rounds = g["critiques"]
                if args.action == "verdict":
                    if not rounds or "verdict" in rounds[-1]:
                        raise ObjectiveError("no open critique reservation for this scope")
                    rounds[-1].update(verdict=args.verdict, ruling=args.ruling)
                else:
                    digest = hashlib.sha256(args.plan.read_bytes()).hexdigest()
                    if rounds and (rounds[-1].get("verdict") != "REVISE" or digest in g["waves"]):
                        raise ObjectiveError("critique already settled or reserved; carry its ruling forward, or supply changed evidence after REVISE")
                    cap = g["limit"] + sum(e["extra"] for e in g.get("extensions", []))
                    if len(rounds) >= cap:
                        raise ObjectiveError(f"critique allowance exhausted ({len(rounds)}/{cap}); disposition required")
                    g["waves"].append(digest)
                    rounds.append({"task": args.task, "digest": digest})
            write_json(path, record)
            print(path)
            return 0
    except BlockingIOError:
        print("at task objective: run in progress; wait for its execution worker")
        return 4
    except (OSError, ObjectiveError) as exc:
        print(f"at task objective: {exc}")
        return 1


def reconcile(repo, args):
    """Attach the recovered response exactly once. The original reservation remains charged."""
    run = repo / "docs/tasks_manager/_runs" / validate_id(args.task)
    if not run.is_dir() or not args.authorized_by.strip() or not args.reason.strip():
        raise ObjectiveError("reconciliation needs an existing run, authorizer and reason")
    with locked(run, nonblocking=True):
        pairs = [(path, read_json(path)) for path in run.glob("*/dispatches/*.json")]
        hits = [(path, event) for path, event in pairs if event.get("id") == args.receipt]
        if len(hits) != 1 or hits[0][1].get("status") not in ("failed", "reserved"):
            raise ObjectiveError("receipt must identify one unresolved dispatch")
        path, event = hits[0]
        if event["stage"] == "final-fix":
            record = read_json(run / "final/repair.json", {})
            if record.get("status") != "reserved" or record.get("receipt") != path.name:
                raise ObjectiveError("receipt does not belong to the currently reserved final repair")
        report = args.report.read_text()
        if not re.search(r"^#+ Status: (?:DONE|DONE_WITH_CONCERNS|BLOCKED|NEEDS_CONTEXT)\b", report, re.M):
            raise ObjectiveError("recovered report needs the worker status block")
        event.update(status="completed", reply=report, session=None,
                     reconciliation={"by": args.authorized_by, "reason": args.reason})
        write_json(path, event)
        print(path)
    return 0
