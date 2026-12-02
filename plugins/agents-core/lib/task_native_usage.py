"""Optional, local evidence linking a named native Codex assignment to its provider records."""
import argparse
import hashlib
import io
import json
import os
import re
import stat
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from pathlib import Path

from task_report import ID_RE, ReportError, collect_activity
from task_report_inputs import directory, read_text, task_state
from task_usage import THREAD, FIELDS, add_response, rollout, timestamp, token_fields, provider_usage
from task_usage_distribution import request_input_distribution

ROLES = ("execution-worker", "implementer", "reviewer", "researcher", "plan-critic", "security-auditor", "spec-validator")
GATE = re.compile(r"phase-[1-9][0-9]*|final")


def assignment(task, gate, role, attempt):
    if (not isinstance(task, str) or not ID_RE.fullmatch(task) or not isinstance(gate, str)
            or not GATE.fullmatch(gate) or role not in ROLES or type(attempt) is not int or attempt < 1):
        raise ValueError("invalid native task, gate, requested role or attempt")
    return "_".join(("usage", task.lower(), gate, role, str(attempt))).replace("-", "_")


def run_dir(repo, task):
    if not isinstance(task, str) or not ID_RE.fullmatch(task):
        raise ValueError("invalid task ID")
    return repo / "docs/tasks_manager/_runs" / task


def check_run(repo, task, gate):
    run = run_dir(repo, task)
    state = task_state(run / "state.md", task)
    if state is None or (gate.startswith("phase-") and gate[6:] not in {row[0] for row in state.rows}):
        raise ValueError("native assignment has no matching task run and gate")
    return run


ERRORS = (OSError, KeyError, TypeError, ValueError, OverflowError, RuntimeError, ReportError)


@dataclass
class Trace:
    meta: dict
    usage: list = field(default_factory=list)
    calls: dict = field(default_factory=lambda: defaultdict(set))
    starts: dict = field(default_factory=lambda: defaultdict(set))
    ends: dict = field(default_factory=lambda: defaultdict(set))
    updates: list = field(default_factory=list)
    deliveries: list = field(default_factory=list)
    native_valid: bool = True

    def count(self, window=None):
        found, partial = {}, False
        for when, key, counts in self.usage:
            if window and when and not window[0] <= when <= window[1]:
                continue
            if key is None or when is None:
                partial = True
            else:
                add_response(found, key, counts)
        return found, partial

    def observe(self, row, thread, native):
        data = row.get("payload")
        kind = row.get("type")
        when = timestamp(row.get("timestamp"))
        if kind == "token_usage_record":
            if not isinstance(data, dict) or not data.get("thread_id"):
                self.usage.append((when, None, None))
            elif data["thread_id"] == thread:
                key = data.get("response_id")
                counts = token_fields(data.get("usage"), FIELDS)
                if counts[0] is not None and counts[1] is not None and counts[1] > counts[0]:
                    counts[1] = None
                self.usage.append((when, key if isinstance(key, str) and key.strip() else None, counts))
            return
        if not native or not isinstance(data, dict):
            return
        item_type = data.get("type")
        if kind == "event_msg" and item_type == "token_count":
            self.usage.append((when, None, None))
        if kind == "response_item" and item_type == "function_call":
            tool = data.get("name")
            if tool in ("spawn_agent", "followup_task", "send_message"):
                args = json.loads(data.get("arguments", "{}"))
                if not isinstance(args, dict):
                    raise ValueError("invalid native tool arguments")
                if tool == "spawn_agent":
                    self.calls[data.get("call_id")].add((args.get("task_name"), when))
                else:
                    self.updates.append((args.get("target"), when))
        if kind == "response_item" and item_type == "agent_message":
            recipient = data.get("recipient")
            content = data.get("content")
            first = content[0] if isinstance(content, list) and content else None
            text = first.get("text") if isinstance(first, dict) else None
            initial = (isinstance(recipient, str) and data.get("author") == "/root" and isinstance(text, str)
                       and text.startswith(f"Message Type: NEW_TASK\nTask name: {recipient}\nSender: /root\n"))
            self.deliveries.append((recipient, when, initial))
        item = data.get("item")
        if (kind == "event_msg" and item_type == "item_completed" and isinstance(item, dict)
                and item.get("type") == "SubAgentActivity"):
            child = item.get("agent_thread_id")
            if item.get("kind") == "started":
                self.starts[child].add((item.get("id"), item.get("agent_path"), when))
            elif item.get("kind") == "completed":
                self.ends[child].add(when)


def child_spawn(meta):
    source = meta.get("source")
    sub = source.get("subagent") if isinstance(source, dict) else None
    spawn = sub.get("thread_spawn") if isinstance(sub, dict) else None
    return spawn if isinstance(spawn, dict) else {}


class Rollouts:
    def __init__(self):
        self.home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        self.traces = {}

    def get(self, checkout, thread, start, kind, *, branch=None, parent=None, agent_path=None):
        if not isinstance(thread, str) or not THREAD.fullmatch(thread):
            raise ValueError("provider thread UUID required")
        path = rollout(self.home, thread, start)
        if path is None:
            raise ValueError("provider rollout missing or ambiguous")

        def validate(meta):
            if meta.get("id") != thread or meta.get("cwd") != str(checkout):
                raise ValueError("provider session identity or checkout mismatch")
            if kind == "child":
                spawn = child_spawn(meta)
                if (not parent or not agent_path or spawn.get("parent_thread_id") != parent
                        or spawn.get("agent_path") != agent_path or meta.get("parent_thread_id") not in (None, parent)
                        or meta.get("forked_from_id") not in (None, parent)):
                    raise ValueError("native child lineage mismatch")
                return

            if meta.get("parent_thread_id") is not None or meta.get("forked_from_id") is not None:
                raise ValueError("expected a direct user rollout")
            source, origin = meta.get("source"), meta.get("thread_source")
            if kind == "coordinator":
                if source not in ("cli", "exec", "vscode") or origin not in (None, "user"):
                    raise ValueError("expected a direct user coordinator rollout")
            elif kind == "scripted":
                if source != "exec" or origin != "user":
                    raise ValueError("scripted rollout source mismatch")
                git = meta.get("git")
                if branch and git is not None and (not isinstance(git, dict) or git.get("branch") not in (None, branch)):
                    raise ValueError("scripted rollout branch mismatch")
            else:
                raise ValueError("unknown rollout kind")

        native = kind != "scripted"
        if path in self.traces:
            trace = self.traces[path]
            validate(trace.meta)
        else:
            trace = self.read(path, thread, native, validate)
            self.traces[path] = trace
        if native and not trace.native_valid:
            raise ValueError("native provider records unverified")
        return trace

    @staticmethod
    def read(path, thread, native, validate):
        with directory(path.parent) as parent:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, "rb", buffering=0) as raw:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise ValueError("provider rollout must be a regular file")
                # Buffering the header could prefetch body bytes from a foreign checkout.
                first = json.loads(raw.readline())
                if (not isinstance(first, dict) or first.get("type") != "session_meta"
                        or not isinstance(first.get("payload"), dict)):
                    raise ValueError("invalid provider session metadata")
                meta = first["payload"]
                validate(meta)
                trace = Trace({k: meta[k] for k in ("id", "cwd", "source", "thread_source", "parent_thread_id",
                                                    "forked_from_id", "git", "agent_role") if k in meta}, native_valid=native)
                with io.BufferedReader(raw) as stream:
                    for line in stream:
                        if not native and b'"token_usage_record"' not in line:
                            continue
                        try:
                            row = json.loads(line)
                            if not isinstance(row, dict):
                                raise ValueError("invalid provider record")
                            trace.observe(row, thread, native)
                        except (TypeError, ValueError, RecursionError):
                            trace.native_valid = False
                            if b'"token_usage_record"' in line:
                                trace.usage.append((None, None, None))
                return trace

    def scripted(self, launch, event):
        if launch is None:
            return {}, False
        checkout, branch = launch
        start, end = (timestamp(event.get(k)) for k in ("started", "finished"))
        if (event.get("context") != "fresh" or event.get("dispatch_cwd") != str(checkout)
                or not start or not end or start > end):
            return {}, False
        try:
            trace = self.get(checkout, event.get("codex_thread_id"), start, "scripted", branch=branch)
        except ERRORS:
            return {}, False
        return trace.count((start, end))


def observe(repo, task, receipt, store):
    gate, role, attempt = (receipt.get(k) for k in ("gate", "role", "attempt"))
    name = assignment(task, gate, role, attempt)
    check_run(repo, task, gate)
    parent = receipt.get("parent")
    day = date.fromisoformat(receipt["parent_date"])
    root = store.get(repo, parent, datetime.combine(day, time(), timezone.utc), "coordinator")
    calls, starts, ends, updates = root.calls, root.starts, root.ends, root.updates
    call_ids = [cid for cid, values in calls.items() if any(value[0] == name for value in values)]
    if len(call_ids) != 1 or not isinstance(call_ids[0], str) or not call_ids[0] or len(calls[call_ids[0]]) != 1:
        raise ValueError("missing or ambiguous named spawn call")
    call = call_ids[0]
    matches = [(child, path, when) for child, values in starts.items() for cid, path, when in values if cid == call]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous provider child start")
    child, path, start = matches[0]
    if (child == parent or not isinstance(child, str) or not THREAD.fullmatch(child) or len(starts[child]) != 1
            or path != "/root/" + name or (receipt.get("child") and receipt["child"] != child)):
        raise ValueError("native launch identity conflict")
    called = next(iter(calls[call]))[1]
    if not start or not called or called > start or not ends[child] or None in ends[child]:
        raise ValueError("native launch interval unknown")
    end = min(ends[child])
    if end < start or any((target in (None, child, path, name) and (when is None or start <= when <= end))
                          for target, when in updates):
        raise ValueError("native launch interval ambiguous")
    trace = store.get(repo, child, start, "child", parent=parent, agent_path=path)
    spawn = child_spawn(trace.meta)
    deliveries = [initial for target, when, initial in trace.deliveries
                  if target in (None, path, name, child) and (when is None or called <= when <= end)]
    if deliveries and deliveries != [True]:
        raise ValueError("native assignment has conflicting deliveries")
    roles = {value for value in (spawn.get("agent_role"), trace.meta.get("agent_role")) if value is not None}
    observed = next(iter(roles)) if len(roles) == 1 and roles.issubset(ROLES) else "unknown"
    link = dict(gate=gate, role=role, attempt=attempt, parent=parent, parent_date=day.isoformat(),
                child=child, call_sha256=hashlib.sha256(call.encode()).hexdigest())
    found, partial = trace.count((start, end))
    return link, observed, found, partial, root


def matches(receipt, link):
    if isinstance(receipt, dict) and "call_sha256" not in receipt and isinstance(receipt.get("call_id"), str):
        # Receipts from the initial local prototype stored the provider identifier verbatim.
        receipt = receipt.copy()
        receipt["call_sha256"] = hashlib.sha256(receipt.pop("call_id").encode()).hexdigest()
    return receipt == link


def persist(run, link):
    """Atomically publish a complete immutable receipt. Replays compare its contents."""
    with directory(run) as rd:
        try:
            os.mkdir("native-usage", mode=0o700, dir_fd=rd)
        except FileExistsError:
            pass
    with directory(run / "native-usage") as dest:
        tmp = "." + uuid.uuid4().hex
        name = link["child"] + ".json"
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=dest)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(link, stream, sort_keys=True)
                stream.write("\n")
            try:
                os.link(tmp, name, src_dir_fd=dest, dst_dir_fd=dest)
            except FileExistsError:
                if not matches(json.loads(read_text(dest, name)), link):
                    raise ValueError("existing native receipt conflicts with this assignment")
        finally:
            os.unlink(tmp, dir_fd=dest)


def receipts(repo, task):
    path = run_dir(repo, task) / "native-usage"
    try:
        with directory(path) as d:
            for name in sorted(os.listdir(d)):
                if not name.endswith(".json"):
                    continue
                try:
                    rec = json.loads(read_text(d, name))
                    if not isinstance(rec, dict) or name != str(rec.get("child")) + ".json":
                        raise ValueError("invalid native receipt identity")
                except ERRORS:
                    rec = None
                yield rec
    except FileNotFoundError:
        if path.exists():
            raise


def totals(found, empty_known=False):
    if empty_known and not found:
        return "responses 0, input 0 (cached subset 0), cache writes 0, output 0"
    values = list(found.values())
    sums = [sum(v) if None not in v else "unknown" for v in zip(*values)] or ["unknown"] * 4
    return (f"responses {len(found) or 'unknown'}, input {sums[0]} (cached subset {sums[1]}), "
            f"cache writes {sums[2]}, output {sums[3]}")


@dataclass
class Measurement:
    thread: str
    found: dict
    partial: bool
    allocated: int = 0


class UsageGroup:
    """Reconcile only the explicitly named live tasks before rendering any totals."""

    def __init__(self, repo, tasks):
        self.activity = {}
        self.native = defaultdict(list)
        self.scripted = {}
        self.roots = {}
        self.linked = defaultdict(set)
        store = Rollouts()
        root_traces = {}
        claims = defaultdict(list)
        for task in dict.fromkeys(tasks):
            run = run_dir(repo, task)
            state = task_state(run / "state.md", task)
            if state is None:
                continue
            self.activity[task] = collect_activity(run, True, repo, state)
            for rec in receipts(repo, task):
                try:
                    if rec is None:
                        raise ValueError("unreadable native receipt")
                    link, role, found, partial, root = observe(repo, task, rec, store)
                    if not matches(rec, link):
                        raise ValueError("native receipt differs from verified launch")
                except ERRORS:
                    self.native[task].append(None)
                    continue
                parent = link["parent"]
                if parent in root_traces and root_traces[parent] is not root:
                    raise ValueError("coordinator rollouts disagree")
                if parent not in self.roots:
                    root_traces[parent] = root
                    self.roots[parent] = Measurement(parent, *root.count())
                self.linked[parent].add(task)
                measure = Measurement(link["child"], found, partial)
                self.native[task].append((link, role, measure))
                for key in found:
                    claims[key].append(measure)

        for task, (events, checkouts, *_) in self.activity.items():
            for key, event in events.items():
                if event.get("provider") == "codex":
                    measure = Measurement(event.get("codex_thread_id"), *store.scripted(checkouts[key], event))
                    self.scripted[task, key] = measure
                    for response in measure.found:
                        claims[response].append(measure)
        self.reconcile(claims)

    def reconcile(self, claims):
        coordinators = defaultdict(list)
        for root in self.roots.values():
            for key in root.found:
                coordinators[key].append(root)
        for key in claims.keys() | coordinators.keys():
            owners, roots = claims[key], coordinators[key]
            if len(owners) == 1 and len(roots) == 1 and owners[0].thread == roots[0].thread:
                # The verified scripted window owns this coordinator response.
                roots[0].allocated += 1
                add_response(owners[0].found, key, roots[0].found.pop(key))
            elif len(owners) + len(roots) > 1:
                for measure in owners + roots:
                    del measure.found[key]
                    measure.partial = True

    def codex_lines(self, task, events, coverage_unknown):
        def read(event):
            measure = self.scripted[task, event["id"]]
            return measure.found, measure.partial
        return provider_usage(events, coverage_unknown, "Codex", read)

    def native_lines(self, task):
        result, samples = [], defaultdict(list)
        for rec in self.native[task]:
            if rec is None:
                result.append("Native Codex assignment usage unknown (provider link or interval unverified).")
                continue
            link, role, measure = rec
            result.append(f"Native Codex {link['gate']} attempt {link['attempt']}, requested {link['role']}, "
                          f"observed role {role}: {totals(measure.found)}; provider cost unknown."
                          + (" Additional response coverage unknown." if measure.partial else ""))
            samples[role].extend(counts[0] for counts in measure.found.values())
        for role, inputs in sorted(samples.items()):
            result.append(request_input_distribution("Codex native", role, inputs))
        if result:
            scope = ", ".join(sorted(self.activity))
            result.append(f"Codex attribution scope: {scope}. Allocations outside these tasks and unrecorded native usage are unknown.")
        return result

    def shared_lines(self):
        for parent, tasks in sorted(self.linked.items()):
            root = self.roots[parent]
            remaining = totals(root.found, root.allocated and not root.partial)
            yield (f"Coordinator {parent}, linked tasks {', '.join(sorted(tasks))}, "
                   f"remaining session responses after named task allocations: {remaining}."
                   + (" Additional response coverage unknown." if root.partial else ""))
        if not self.linked:
            yield "Coordinator usage unknown (no verified native assignment links)."
        if any(rec is None for records in self.native.values() for rec in records):
            yield "Additional coordinator links unknown (unverified native receipt)."
        if self.linked:
            yield "Allocations outside the named tasks are unknown."


def main(argv, repo):
    parser = argparse.ArgumentParser(prog="at task native-usage")
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("name", "record"):
        sub = subs.add_parser(action)
        sub.add_argument("task")
        sub.add_argument("--gate", required=True)
        sub.add_argument("--role", required=True, choices=ROLES)
        sub.add_argument("--attempt", required=True, type=int)
        if action == "record":
            sub.add_argument("--parent", required=True)
            sub.add_argument("--parent-date", required=True, help="date of the coordinator rollout (YYYY-MM-DD)")
            sub.add_argument("--child", help="provider UUID if exposed")
    shared = subs.add_parser("shared")
    shared.add_argument("tasks", nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.action == "shared":
            group = UsageGroup(repo, args.tasks)
            if set(args.tasks) != group.activity.keys():
                raise ValueError("task run missing")
            for line in group.shared_lines():
                print(line)
        else:
            name = assignment(args.task, args.gate, args.role, args.attempt)
            run = check_run(repo, args.task, args.gate)
            if args.action == "name":
                print(name)
            else:
                rec = vars(args)
                link, *_ = observe(repo, args.task, rec, Rollouts())
                persist(run, link)
                print(f"Recorded native usage evidence for {name} ({link['child']}).")
    except ERRORS:
        # Provider parse errors can carry raw field contents. Keep those local.
        print("at: native usage evidence unavailable; verify task, assignment, provider records and links.", file=sys.stderr)
        return 2
    return 0
