"""Read one checkout's maintenance checkpoint. Emit at most 8 KiB, including the newline."""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import sys

MAX_OUTPUT = 8192
MAX_INPUT = 256 * 1024
TM = Path("docs/tasks_manager")


class Inputs:
    """Open only regular local files, traversing each directory with O_NOFOLLOW."""

    def __init__(self, root):
        self.root = root
        self.observed = hashlib.sha256()
        self.bytes_left = 4 * MAX_INPUT
        self.entries_left = 4096
        self.lookups_left = 4096

    @contextmanager
    def directory(self, path):
        self.lookups_left -= 1
        if self.lookups_left < 0 or len(path.parts) > 32:
            raise ValueError("checkpoint path lookup budget exceeded")
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("checkpoint refers outside this checkout")
        flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
        with ExitStack() as stack:
            fd = os.open(self.root, flags)
            stack.callback(os.close, fd)
            for part in path.parts:
                fd = os.open(part, flags, dir_fd=fd)
                stack.callback(os.close, fd)
            yield fd

    def names(self, path):
        try:
            with self.directory(path) as fd, os.scandir(fd) as entries:
                names = []
                for entry in entries:
                    self.entries_left -= 1
                    if self.entries_left < 0:
                        raise ValueError("checkpoint directory scan exceeds 4096 entries")
                    names.append(entry.name)
                return sorted(names)
        except FileNotFoundError:
            return None

    def confirm_task_file(self, todo, task):
        names = self.names(todo.parent)
        require(names and [name for name in names if name.startswith(task + "-") and name.endswith(".md")] == [todo.name])

    def pointer(self, path):
        with self.directory(path.parent) as parent:
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            self.observe(path, info)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("evidence pointer must refer to a regular local file")
        return str(path)

    def observe(self, path, info):
        self.observed.update(os.fsencode(path) + b"\0")
        self.observed.update(str((info.st_dev, info.st_ino, info.st_ctime_ns, info.st_size)).encode())

    def read(self, path, *, plain=False):
        with self.directory(path.parent) as parent:
            fd = os.open(path.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(fd)
                self.observe(path, info)
                if plain and (info.st_mode & 0o111 or info.st_nlink != 1):
                    raise ValueError("reviewed input must be a plain content file")
                budget = min(MAX_INPUT, self.bytes_left)
                if not stat.S_ISREG(info.st_mode) or info.st_size > budget:
                    raise ValueError("checkpoint input is not a regular file within the read budget")
                data = stream.read(budget + 1)
                if len(data) > budget:
                    raise ValueError("checkpoint input exceeds the read budget")
                self.bytes_left -= len(data)
                self.observed.update(hashlib.sha256(data).digest())
                return data

    def record(self, path, optional=False):
        try:
            result = json.loads(self.read(path), object_pairs_hook=unique)
            if not isinstance(result, dict):
                raise ValueError("checkpoint record must be a JSON object")
            return result
        except FileNotFoundError:
            if optional:
                return None
            raise


TASK = r"[A-Z][A-Z0-9]{0,20}-[0-9]{1,12}"
SHA = r"[0-9a-f]{7,64}"
DIGEST = r"[0-9a-f]{64}"
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
PART = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}"
UNKNOWN = None


def require(condition):
    if not condition:
        raise ValueError("unverified checkpoint field")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def git(root, *args, env=None):
    # Commit messages and local Git metadata can exceed the handoff's file budget.
    def limit_memory():
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        budget = min(n for n in (128 << 20, soft, hard) if n != resource.RLIM_INFINITY)
        resource.setrlimit(resource.RLIMIT_AS, (budget, hard))

    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", root, *args], stderr=subprocess.DEVNULL, timeout=5, preexec_fn=limit_memory,
        env={**(os.environ if env is None else env), "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
             "GIT_NO_REPLACE_OBJECTS": "1"}).decode().rstrip("\n")


def revision(history, sha):
    require(re.fullmatch(SHA, sha))
    matches = [oid for oid in history if oid.startswith(sha)]
    require(len(matches) == 1)
    return matches[0]


def spec_pointer(inputs, todo, ref):
    name, marker, anchor = ref.strip().strip("`").partition("#")
    path = todo if name == "self" else Path(name)
    if name != "self":
        require(str(path) == name and path.parts[:2] in (("docs", "resources"), ("docs", "specs"))
                and path.suffix == ".md" and all(re.fullmatch(PART, part) for part in path.parts))
    body = inputs.read(path).decode()
    if marker:
        require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", anchor))
        # Accept a unique, simple Markdown heading outside fenced code blocks.
        fence = None
        comment = False
        matches = 0
        for line in body.splitlines():
            if not fence and (comment or "<!--" in line):
                comment = line.rfind("<!--") > line.rfind("-->") if "<!--" in line or "-->" in line else comment
                continue
            if delim := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
                if fence is None:
                    fence = delim[1]
                elif delim[1].startswith(fence) and not line[delim.end():].strip():
                    fence = None
            elif not fence and (heading := re.fullmatch(r"#{1,6} ([A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*)", line)):
                matches += heading[1].lower().replace(" ", "-") == anchor
        require(matches == 1)
    if name == "self" and not marker:
        require(any(line.lower() in ("### specification", "### design") for line in body.splitlines()))
    return str(path) + marker + anchor


def number(value):
    require(type(value) is int and 0 <= value <= 1000000)
    return value


def objective(inputs, task, phases):
    path = TM / "_objectives" / (task + ".json")
    record = inputs.record(path, optional=True)
    if record is None:
        return UNKNOWN
    if "objective" in record:
        require(re.fullmatch(TASK, record["objective"]))
        path = path.with_name(record["objective"] + ".json")
        record = inputs.record(path)
    require(record["active"] == task)
    gates = {}
    for name, gate in record["gates"].items():
        require(name in phases or name == "final")
        waves = gate["waves"]
        require(isinstance(waves, list) and all(isinstance(w, str) and w for w in waves)
                and len(set(waves)) == len(waves))
        cap = number(gate["limit"]) + sum(number(item["extra"]) for item in gate.get("extensions", []))
        require(len(waves) <= cap and type(gate.get("exhausted", False)) is bool)
        pending = []
        calls = gate.get("native", {})
        require(set(w[7:] for w in waves if w.startswith("native/")) == set(calls))
        for key, call in calls.items():
            n = number(call["wave"])
            require(n > 0 and call["key"] == key and waves[n - 1] == "native/" + key and call["task"] == task)
            if "report" not in call:
                pending.append(n)
            else:
                report = Path(call["report"])
                require(report.is_relative_to(TM / "_runs" / task) and report.suffix == ".md"
                        and all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", p) for p in report.parts))
                require(hashlib.sha256(inputs.read(report)).hexdigest() == call["sha256"])
        gates[name] = dict(limit=cap, spent=len(waves), remaining=cap-len(waves),
                           exhausted=gate.get("exhausted", False), pending_native_waves=pending)
    return {"source": str(path), "gates": gates}


def dispatches(inputs, run, stage, phase):
    folder = run / stage / "dispatches"
    names = inputs.names(folder)
    if names is None:
        return UNKNOWN
    outstanding = []
    for name in names:
        if not name.endswith(".json"):
            continue
        require(re.fullmatch(DIGEST + r"\.json", name))
        path = folder / name
        rec = inputs.record(path)
        require(number(rec["phase"]) == phase and rec["scope_revision"] == path.stem
                and rec["gate"] == ("phase" if phase else "final")
                and rec["status"] in ("failed", "reserved", "completed"))
        if rec["status"] != "completed":
            require(re.fullmatch(r"[0-9a-f]{32}", rec["id"])
                    and rec["provider"] in ("codex", "claude")
                    and rec["role"] in ("implementer", "reviewer", "spec-validator", "security-auditor"))
            view = {k: rec[k] for k in ("id", "status", "role", "provider")}
            thread = rec.get("codex_thread_id")
            view["codex_thread_id"] = (thread if rec["provider"] == "codex" and isinstance(thread, str)
                                       and re.fullmatch(UUID, thread) and rec.get("dispatch_cwd") == str(inputs.root)
                                       else None)
            outstanding.append(view | {"source": str(path)})
    return outstanding


def final_review(inputs, run, history, base, task_lines, *, record=None, packaged=False):
    from review_policy import passed_text
    from task_run_evidence import digest

    path = run / "final-outcome.json"
    rec = record if record is not None else inputs.record(path, optional=True)
    if rec is None:
        return {"gate": "open", "status": "unrecorded"}
    result = {"source": str(path), "gate": "open", "status": "unknown"}
    if not rec.get("head") or not rec.get("base"):
        return result
    reviewed = revision(history, rec["head"])
    reviewed_base = revision(history, rec["base"])
    if reviewed != history[0] or reviewed_base != base:
        result["status"] = "stale"
    status = rec.get("status")
    if (status not in ("passed", "blocked", "exhausted") or not rec.get("reports")
            or not all(re.fullmatch(DIGEST, rec.get(key, "")) for key in ("criteria", "policy", "identity"))):
        return result
    if status == "passed" and (rec.get("missing") != [] or not isinstance(rec.get("checks"), list)
                               or not all(isinstance(check, str) for check in rec["checks"])
                               or "Final evidence: " + rec["identity"] not in task_lines):
        return result
    if status == "passed" and packaged:
        from task_run_final import identity
        coverage = rec.get("package_coverage")
        if (not isinstance(coverage, str) or not re.fullmatch(DIGEST, coverage) or rec["checks"] != [] or
                identity(coverage, rec["criteria"], rec["policy"], [], ["peer"], "codex", "claude", None,
                         packaged=True) != rec["identity"]):
            return result
    reports = []
    for name, expected in rec["reports"].items():
        if not re.fullmatch(r"final-review-(?:1|2|spec|quality|security|simplicity|peer|blind)\.md", name):
            return result
        report = inputs.read(run / name).decode().replace("\r\n", "\n").replace("\r", "\n")
        if digest(report) != expected:
            return result
        # Limit the runner's multiline verdict parser before applying its exact PASS rules.
        if status == "passed" and (len(report) > 32768 or report.count("\n") > 256
                                   or re.search(r"\s{257}", report) or not passed_text(report)):
            return result
        reports.append(str(run / name))
    return result | dict(recorded_status=status, recorded_head=reviewed, recorded_base=reviewed_base,
                         reports=sorted(reports))


def checkout_revision(root, *, env=None):
    require(Path(git(root, "rev-parse", "--show-toplevel", env=env)) == root)
    history = git(root, "rev-list", "--first-parent", "--max-count=64", "HEAD", env=env).splitlines()
    require(history and all(re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", oid) for oid in history))
    ref = git(root, "symbolic-ref", "HEAD", env=env)
    require(ref.startswith("refs/heads/"))
    branch = ref.removeprefix("refs/heads/")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", branch))
    return history, branch


def checkpoint(root, task, *, inputs=None, revision_info=None):
    import task_lanes
    import task_provider_profile
    from task_report import clean
    from task_brief import mdtables, parse_task, state_front, STATUSES, VERDICTS

    history, branch = revision_info or checkout_revision(root)
    head = history[0]
    inputs = inputs or Inputs(root)
    run = TM / "_runs" / task
    path = run / "state.md"
    raw = inputs.read(path)
    lines = raw.decode().splitlines()
    front = state_front(path, lines=lines)
    require(len(front) == lines.index("---", 1) - 1)
    todo = Path(front["task_file"])
    require(front["task"] == task and todo.parent == TM / "_todos" and todo.as_posix() == front["task_file"]
            and re.fullmatch(task + "-" + PART + r"\.md", todo.name)
            and Path(front.get("code_repo") or ".") in (Path("."), root) and front["branch"] == branch)
    inputs.confirm_task_file(todo, task)
    base = revision(history, front["base_rev"])
    for key in ("code_policy_rev", "hub_policy_rev"):
        if key in front:
            revision(history, front[key])
    runtime = front["runtime"]
    require(runtime in ("claude", "codex", "inline") and front["autonomy"] in ("L0", "L1", "L2", "L3")
            and front["work_mode"] in ("default-branch", "same-branch", "task-branch", "read-only", "ask"))
    task_text = inputs.read(todo).decode()
    task_lines = task_text.splitlines()
    require(len(lines) <= 4096 and len(task_lines) <= 4096)
    spec = parse_task(task, todo, lines=task_lines)
    require(0 < len(spec.phases) <= 64)
    kind = spec.meta.get("Maintenance scope")
    require(kind in ("translation", "documentation") and spec.meta.get("Task ID") == task
            and spec.meta.get("Repos", ".") in (".", root.name))
    for phase in spec.phases:
        for line in phase.body:
            if not line.lstrip().startswith("Files:"):
                continue
            entries = [item.strip().strip("`").rstrip("/") for item in line.split(":", 1)[1].split(",")]
            require(all(task_lanes.entry_ok(item) and ":" not in item and (
                item == "README.md" or item.startswith("docs/") and Path(item).suffix in ("", ".md", ".rst", ".txt")
                or kind == "translation" and (task_provider_profile.eligible_name(False, item) or
                    item.startswith(("locales/", "translations/", "i18n/"))
                    and Path(item).suffix in ("", ".po", ".json", ".yaml", ".yml", ".ftl", ".ts"))
            ) for item in entries))
    # Duplicate metadata can contradict the declaration even though the normal task reader keeps the last row.
    title_at = next((i for i, line in enumerate(task_lines, 1) if line.startswith("## ")), len(task_lines) + 1)
    keys = [mdtables.split_table_row(line)[0] for line in task_lines[:title_at-1] if line.startswith("|")]
    require(len(keys) == len(set(keys)))
    refs = spec.meta.get("Spec refs")
    refs = ([spec_pointer(inputs, todo, ref) for ref in refs.split(",")]
            if refs and refs.lower() not in ("n/a", "—") else UNKNOWN)
    evidence = {}
    rows = []
    phase_rows = [(i, cells) for i, line in enumerate(lines, 1) if line.startswith("|")
                  if (cells := mdtables.split_table_row(line)) and cells[0].isdigit()]
    require(len(phase_rows) == len(spec.phases) and phase_rows)
    stages = [f"phase-{p.number}" for p in spec.phases]
    active = front["current_phase"]
    require(active in [str(p.number) for p in spec.phases])
    receipts = {}
    for phase, (i, row) in enumerate(phase_rows, 1):
        require(len(row) == 9 and row[0] == str(phase) and row[1] in STATUSES
                and all(v in VERDICTS for v in row[3:6]))
        attempt, count = number(int(row[2])), number(int(row[6]))
        if row[7] != "—":
            revision(history, row[7])
        if row[1] == "committed":
            require(row[7] != "—" and count == 0)
        else:
            worker = row[8] if re.fullmatch(r"(?:copy-worker|agent)-[0-9]{1,8}|" + UUID, row[8]) else UNKNOWN
            rows.append(dict(phase=phase, status=row[1], attempt=attempt, findings=count,
                             worker=worker, state_line=i, recorded_reviews=dict(zip(
                                 ("spec", "quality", "security"), row[3:6]))))
    final_repair = None
    for phase, stage in [(p.number, stages[p.number-1]) for p in spec.phases] + [(0, "final")]:
        folder = run / stage
        names = inputs.names(folder)
        evidence[stage] = (None if names is None else [inputs.pointer(folder / n) for n in names
                           if n in ("gate.json", "repair.json") or re.fullmatch(r"findings-[1-9][0-9]{0,5}\.md", n)])
        receipts[stage] = dispatches(inputs, run, stage, phase)
        if names and "repair.json" in names and not phase:
            repair = inputs.record(folder / "repair.json")
            require(repair["status"] in ("reserved", "reconciled", "reviewed", "settled"))
            final_repair = {"source": str(folder / "repair.json"), "wave": number(repair["wave"]),
                            "status": repair["status"]}
        if phase and any(r["phase"] == phase and r["findings"] for r in rows):
            if not any("/findings-" in p for p in evidence[stage] or []):
                evidence[stage] = UNKNOWN
    holds, decisions = [], []
    for i, line in enumerate(lines, 1):
        line = clean(line).strip()
        if line.startswith(("Ruling:", "Decision:")):
            decisions.append({"kind": line.partition(":")[0].lower(), "state_line": i})
            continue
        # task_report associates both ledger forms with a phase. A phase can be
        # parked by the driver itself when its prerequisites are unfinished.
        phase_note = re.match(r"Phase ([0-9]+):", line)
        parked = re.match(r"Note: (parked|blocked)(?: phase ([0-9]+)\b)?:", line)
        run_block = line.startswith("Run: BLOCKED")
        if phase_note or parked:
            reason = line[(phase_note or parked).end():].lstrip()
        elif run_block:
            reason = line.removeprefix("Run: BLOCKED").lstrip()
        else:
            reason = line.removeprefix("Note:").lstrip()
        named_owner = re.match(r"(?:needs you|owner(?:-only| only)?|question):", reason, re.I)
        # An unqualified parked question is the unattended run's owner handoff.
        owner = bool(named_owner or (parked and parked[1] == "parked" and not parked[2]))
        if owner or parked or run_block:
            raw_phase = phase_note[1] if phase_note else parked[2] if parked else None
            phase = int(raw_phase) if raw_phase else None
            require(phase is None or 1 <= phase <= len(spec.phases))
            holds.append({"decision_owner": "owner" if owner else UNKNOWN, "phase": phase, "action_state_line": i})
    sections = {}
    checkboxes = None
    section = None
    owner = None
    restrictions = []
    phase_lines = []
    for i, line in enumerate(task_lines, 1):
        if line.startswith("|") and i < title_at:
            key = mdtables.split_table_row(line)[0]
            if key == "Owner":
                owner = i
            elif key in ("Autonomy", "Execution", "Repos", "Blocked by"):
                restrictions.append(i)
        elif re.match(r"^\s*(?:Files|After|Authorised|Owner only|Defaults|Watch(?: budget)?|At review cap|Lanes|On refusal|On shared resource):", line):
            restrictions.append(i)
        if line.startswith("#### "):
            phase_lines.append(i)
        if line.startswith("#"):
            section = line.lower().strip("# ")
            if section in ("unattended run", "specification", "design", "acceptance criteria", "related tests"):
                sections.setdefault(section, []).append(i)
        elif section == "acceptance criteria" and re.match(r"\s*[-*] \[", line):
            mark = re.match(r"\s*[-*] \[([ xX])\]\s+\S", line)
            require(mark)
            if checkboxes is None:
                checkboxes = []
            if mark[1] == " ":
                checkboxes.append(i)
    budget = objective(inputs, task, stages)
    final = final_review(inputs, run, history, base, task_lines, packaged=bool(front.get("maintenance_providers")))
    return dict(task=task, maintenance_scope=kind, checkout=str(root), head=head, branch=branch, recorded_base=base,
                dirty_outside_checkpoint=UNKNOWN, task_file=str(todo), state=str(path), current_phase=int(active),
                current_phase_task_line=phase_lines[int(active)-1], restriction_task_lines=restrictions,
                work_mode=front["work_mode"], autonomy=front["autonomy"], runtime=runtime,
                owner_task_line=owner, open_rows=rows, recorded_owner_holds=holds, recorded_decisions=decisions,
                task_sections=sections, unchecked_criterion_lines=checkboxes, spec_refs=refs,
                evidence_paths=evidence, unsettled_dispatches=receipts, objective=budget,
                final_review=final, final_repair=final_repair, external_owner_and_worker_state=UNKNOWN), inputs.observed.digest()


def cmd_restore(args, root):
    if not re.fullmatch(TASK, args.task_id):
        print("ERROR: restore requires one task ID", file=sys.stderr)
        return 2
    lib = Path(os.environ.get("AT_CORE_LIB", Path(__file__).resolve().parents[4] / "agents-core/lib"))
    sys.path.insert(0, str(lib))
    try:
        record, digest = checkpoint(root, args.task_id)
        if checkpoint(root, args.task_id) != (record, digest):
            raise ValueError("changed checkpoint")
        encoded = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
        if len(encoded) > MAX_OUTPUT:
            print("ERROR: required checkpoint exceeds 8192 bytes", file=sys.stderr)
            return 1
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, subprocess.SubprocessError):
        print("ERROR: missing, ineligible, changed or unverifiable local checkpoint; inspect task and run records",
              file=sys.stderr)
        return 1
    sys.stdout.buffer.write(encoded)
    return 0
