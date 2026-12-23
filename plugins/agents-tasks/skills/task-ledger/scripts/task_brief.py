#!/usr/bin/env python3
"""Per-phase briefs and run state for `agents-core:execute-plan`.

Vendored under the `task-ledger` skill; invoked via `at task brief <TASK-ID> --phase N` and
`at task run-state init|check <TASK-ID>`. Python 3 stdlib only.

  brief      extract one phase of a task file into a self-contained brief for an implementer
             subagent: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md
             `at task brief --check FILE` reads a hand-written brief instead and lists the lines it lacks
  run-state  init  — write the resume map docs/tasks_manager/_runs/<TASK-ID>/state.md
             check — validate a state.md
             set   — set a phase row's status and fields; show — one-screen view (task_state.py)
  log, tick  append an execution-log line to the task file; tick a phase's or the acceptance boxes (task_state.py)
  waves      `at task waves <TASK-ID> [--done U,U] [--running U,U] [--parked U,U]`: start waves, merge order, `Execution:` line, or the units ready to refill a lane (task_waves.py)

Phase N is the Nth `#### ` heading in the task file — the same counting rule `sync_todo_ledgers.py`
uses for the `Phase` ledger column, so `--phase 2` here is the `2` in the ledger's `1/2`.

Exit codes: 0 ok, 1 errors, 2 usage.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdtables  # noqa: E402
from sync_todo_ledgers import Generator, read_lines  # noqa: E402

RUNS_DIR = Path("docs/tasks_manager/_runs")
BRIEF_SECTIONS = ("brief", "specification", "design", "acceptance criteria", "related tests")
META_ROWS = ("Task ID", "Type", "Area", "Repos", "Autonomy", "Spec refs")
RUNTIMES = ("claude", "codex", "inline")
STATUSES = ("pending", "implementing", "reviewing", "fixing", "committed", "blocked", "parked")
VERDICTS = ("—", "n/a", "PASS", "FAIL")
LEDGER_PREFIXES = ("Phase ", "Ruling:", "Decision:", "Interface:", "Note:",
                   "PR:", "Merge pending:", "Merged:", "Stack:", "Verified:")  # the merge lines `at pr` reads and writes
STATE_KEYS = ("task", "task_file", "runtime", "base_rev", "branch", "work_mode", "autonomy",
              "current_phase", "updated")
STATE_MAX_LINES = 60
TABLE_HEADER = "| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |"
TABLE_SEP = "|---|---|---|---|---|---|---|---|---|"


@dataclass
class Phase:
    number: int
    heading: str          # text after "#### "
    body: list[str] = field(default_factory=list)


@dataclass
class Task:
    taskid: str
    path: Path
    title: str = ""
    meta: dict[str, str] = field(default_factory=dict)          # original key -> value
    sections: dict[str, list[str]] = field(default_factory=dict)  # lowercased "### x" -> body
    phases: list[Phase] = field(default_factory=list)


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def strip_trailing_blank(lines: list[str]) -> list[str]:
    start, end = 0, len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def parse_task(taskid: str, path: Path, *, lines=None) -> Task:
    task = Task(taskid=taskid, path=path)
    section: str | None = None
    phase: Phase | None = None
    for line in (read_lines(path) if lines is None else lines):
        if line.startswith("|") and task.title == "":
            cells = mdtables.split_table_row(line)
            if len(cells) >= 2 and cells[0] and not mdtables.is_separator(cells):
                if cells[0].lower() != "field":
                    task.meta[cells[0]] = cells[1]
            continue
        if line.startswith("## ") and task.title == "":
            task.title = line[3:].strip()
            continue
        if line.startswith("#### "):
            phase = Phase(number=len(task.phases) + 1, heading=line[5:].strip())
            task.phases.append(phase)
            section = None
            continue
        if line.startswith("### "):
            phase = None
            name = line[4:].strip().lower()
            section = name if name in BRIEF_SECTIONS else None
            if section is not None:
                task.sections.setdefault(section, [])
            continue
        if line.startswith("## ") or line.strip() == "---":
            phase = None
            section = None
            continue
        if phase is not None:
            phase.body.append(line)
        elif section is not None:
            task.sections[section].append(line)
    for p in task.phases:
        p.body = strip_trailing_blank(p.body)
    for name in list(task.sections):
        task.sections[name] = strip_trailing_blank(task.sections[name])
    return task


def phase_title(phase: Phase) -> str:
    return re.sub(r"^Phase\s+\d+\s*:\s*", "", phase.heading, flags=re.IGNORECASE)


def render_brief(task: Task, n: int, root: Path) -> str:
    phase = task.phases[n - 1]
    task_rel = task.path.relative_to(root).as_posix()
    report_rel = (RUNS_DIR / task.taskid / f"phase-{n}" / "report.md").as_posix()
    out: list[str] = [
        f"# Brief — {task.taskid} · phase {n} of {len(task.phases)}: {phase_title(phase)}",
        "",
        f"Task file: `{task_rel}` (do not read it; this brief is your full context)",
        f"Report file: `{report_rel}`",
        f"Generated: {now_iso()} by `at task brief {task.taskid} --phase {n}`",
        "",
        "## Task",
        "",
        f"**{task.title}**",
    ]
    if task.sections.get("brief"):
        out += [""] + task.sections["brief"]
    rows = [(k, task.meta[k]) for k in META_ROWS if task.meta.get(k)]
    if rows:
        out += ["", "## Metadata", "", "| Field | Value |", "|---|---|"]
        out += [f"| {k} | {v} |" for k, v in rows]
    out += ["", "## This phase", "",
            f"Phase {n} of {len(task.phases)}. Its checklist below is the whole scope of this dispatch: do not pull",
            "later phases forward, and do not stop short of it. The task-wide acceptance criteria further down are",
            "context — they are verified after the last phase, not against this phase alone.",
            "", f"#### {phase.heading}"]
    if phase.body:
        out += [""] + phase.body
    for name, heading in (("acceptance criteria", "Acceptance criteria (whole task — verified after the last phase)"),
                          ("related tests", "Related tests"),
                          ("specification", "Specification"),
                          ("design", "Design")):
        body = task.sections.get(name)
        if body:
            out += ["", f"## {heading}", ""] + body
    refs = task.meta.get("Spec refs", "")
    if refs and refs.upper() != "N/A":
        out += ["", "## Spec refs", ""]
        for ref in (r.strip() for r in refs.split(",")):
            if not ref:
                continue
            out.append("- the Specification / Design sections above" if ref == "self" else f"- `{ref}`")
    front = state_front(root / RUNS_DIR / task.taskid / "state.md")
    if front.get("code_repo"):
        out += ["", "## Code checkout", "",
                f"`{code_checkout(front, root).resolve()}`, branch `{front.get('branch', 'unknown')}`. "
                "Work only there; do not commit, switch branches or stash."]
    out += [
        "",
        "## Orchestrator notes",
        "",
        "<!-- appended by agents-core:execute-plan: work mode, autonomy, scope fence, Interface:/Ruling: lines -->",
        "",
        "## Report contract",
        "",
        "- Write `## Test plan` first in your reply's report, before code: one row per behaviour in this phase's checklist,",
        "  the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line",
        "  reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.",
        "- The report holds the `## Status:` block, files changed, and every check you ran with its result.",
        "- A dispatch prompt naming `Report: <path>`: your reply is the full report, its status block ends with",
        "  that `Report:` line, and the stop hook saves it. A prompt naming `Report path:`: write the report",
        "  there and reply in at most 15 lines, ending with the `## Status:` block.",
        "- Do not commit or stage. Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.",
        "- Do not edit outside the scope fence in the orchestrator notes; report NEEDS_CONTEXT instead.",
        "",
    ]
    return "\n".join(out)


def render_state(task: Task, root: Path, args: argparse.Namespace) -> str:
    task_rel = task.path.relative_to(root).as_posix()
    policy_revisions = []
    code = code_checkout({"code_repo": getattr(args, "code_repo", "")}, root)
    for name, checkout in (("hub_policy_rev", root), ("code_policy_rev", code)):
        if checkout.is_dir() and (checkout / ".git").exists():
            pinned = subprocess.run(["git", "-C", str(checkout), "rev-parse", "--verify", "HEAD"],
                                    capture_output=True, text=True)
            if pinned.returncode == 0:
                policy_revisions.append(f"{name}: {pinned.stdout.strip()}")
    out = [
        "---",
        f"task: {task.taskid}",
        f"task_file: {task_rel}",
        f"runtime: {args.runtime}",
        f"base_rev: {args.base}",
        *policy_revisions,
        f"branch: {args.branch}",
        f"work_mode: {args.work_mode}",
        f"autonomy: {args.autonomy}",
        *([f"code_repo: {args.code_repo}"] if getattr(args, "code_repo", "") else []),
        "current_phase: 1",
        f"updated: {now_iso()}",
        "---",
        f"# Run ledger — {task.taskid}",
        "",
        TABLE_HEADER,
        TABLE_SEP,
    ]
    out += [f"| {p.number} | pending | 0 | — | — | — | 0 | — | — |" for p in task.phases]
    out += ["", f"Note: initialised by `at task run-state init {task.taskid}`; edited by the orchestrator only."]
    made = created_line(root, code, args.branch)
    out += [made, ""] if made else [""]
    return "\n".join(out)


def integration_branches(root: Path) -> set[str]:
    """The `Integration branch` column of .config/repos.project.md."""
    f, col, found = root / ".config/repos.project.md", None, set()
    for line in read_lines(f) if f.is_file() else []:
        cells = [c.strip(" \t`") for c in line.split("|")[1:-1]]
        if "Integration branch" in cells:
            col = cells.index("Integration branch")
        elif col is not None and col < len(cells):
            found.add(cells[col])
    return found


def created_line(root: Path, code: Path, branch: str) -> str | None:
    """`Created: <branch> <git common dir>` when the run's branch is its own: not protected, default or integration,
    and on no remote yet. block-dangerous-git.sh reads this exact line to allow the run's lease push. None on any doubt."""
    def git(*args: str) -> str | None:
        p = subprocess.run(["git", "-C", str(code), *args], capture_output=True, text=True, check=False)
        return p.stdout if p.returncode == 0 else None

    common = git("rev-parse", "--git-common-dir")
    refs = git("for-each-ref", "--format=%(refname) %(symref)", "refs/remotes")
    if branch == "unknown" or common is None or refs is None or git("check-ref-format", "--branch", branch) is None:
        return None
    protected = [*(git("config", "--get", "agents.protectedBranches") or "").split(), "main", "master", "develop"]
    if any(fnmatch.fnmatchcase(branch, p) for p in protected) or branch in integration_branches(root):
        return None
    for row in refs.splitlines():  # a tracking ref of that name, or a remote's default pointing at it
        if any(ref.split("/", 3)[3:] == [branch] for ref in row.split()):
            return None
    return f"Created: {branch} {os.path.realpath(code / common.strip())}"


def git_has_commit(root: Path, sha: str) -> bool | None:
    """True/False when root is a git repo, None when it is not."""
    if not (root / ".git").exists():
        return None
    rc = subprocess.run(["git", "-C", str(root), "cat-file", "-e", "--end-of-options", f"{sha}^{{commit}}"],
                        capture_output=True, check=False).returncode
    return rc == 0


def peer_required(repo: Path) -> bool:
    """True when `at peer enable ... --required` set agents.peerRequired in this checkout."""
    rc = subprocess.run(["git", "-C", str(repo), "config", "--type=bool", "--get", "agents.peerRequired"],
                        capture_output=True, text=True, check=False)
    return rc.returncode == 0 and rc.stdout.strip() == "true"


def code_checkout(front: dict, root: Path) -> Path:
    """The run's code checkout: `code_repo:` relative to `root` unless absolute; `root` when unset."""
    code = Path(front.get("code_repo") or ".")
    return code if code.is_absolute() else root / code


def state_front(path: Path, *, lines=None) -> dict[str, str]:
    """A run state's frontmatter as a dict; {} when the file is missing or has none."""
    if lines is None:
        lines = read_lines(path) if path.is_file() else []
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        return {}
    return {k.strip(): v.strip() for k, sep, v in (ln.partition(":") for ln in lines[1:lines.index("---", 1)]) if sep}


def qualified_checkouts(root: Path, code: Path, task: Task, slugs: set[str]) -> dict[str, Path]:
    """Resolve named task repositories using the local worktree map."""
    import review_policy
    import sup_workers
    import task_report

    try:
        _, mapping = sup_workers._repos(root)
    except sup_workers.Refused as exc:
        raise ValueError(str(exc)) from exc
    checkouts = {}
    for slug in slugs & sup_workers._task_repos(root, task.taskid, task.meta):
        if slug in mapping:
            checkouts[slug] = task_report.mapped_worktree(root, code, mapping[slug])
        elif (root / ".git").exists() and slug == review_policy.repo_label(root):
            checkouts[slug] = root
    return checkouts


def is_ancestor(checkout, earlier, later):
    result = subprocess.run(["git", "-C", str(checkout), "merge-base", "--is-ancestor", "--end-of-options", earlier, later],
                            capture_output=True, text=True)
    if result.returncode not in (0, 1):
        raise ValueError(f"{checkout}: {result.stderr.strip()}")
    return result.returncode == 0


def final_review_errors(path, task, root, front, ledger, code, phases, checkouts):
    """Check each phase at its recorded commit and each checkout's final evidence at its live inputs."""
    import review_policy
    import task_report

    primary_rev = front.get("code_policy_rev") or front.get("base_rev")
    hub_rev = front.get("hub_policy_rev") or ("HEAD" if front.get("code_repo") else primary_rev)
    hub_rev = hub_rev if hub_rev not in ("unknown", "", None) else "HEAD"
    if checkouts:
        paths = {checkout: slug for slug, checkout in checkouts.items() if checkout in phases}
        paths.setdefault(code, code.name)
        receipts = [json.loads(p.read_text()) for p in (path.parent / "review-evidence").glob("*.json")]
        if not all(isinstance(rec, dict) for rec in receipts):
            raise ValueError("invalid review evidence: expected an object per receipt")
        try:
            targets = task_report.review_bases(root, task.taskid, front, ledger, paths, receipts)
        except task_report.ReportError as exc:
            raise ValueError(str(exc)) from exc
    else:
        targets = {code.name: (code, primary_rev)}

    errors = []
    for label, (checkout, base) in targets.items():
        code_rev = base if base not in ("unknown", "", None) else "HEAD"
        previous = code_rev
        commits = phases.get(checkout, [])
        if checkouts and commits:
            last_n, last_sha = commits[-1]
            if not is_ancestor(checkout, last_sha, "HEAD"):
                errors.append(f"{label} HEAD does not contain phase {last_n} commit {last_sha}")
                continue
        for n, commit in commits:
            if checkouts and not is_ancestor(checkout, previous, commit):
                errors.append(f"{label} phase {n} commit {commit} does not descend from {previous}")
                break
            touched = review_policy.changed_paths(checkout, previous, commit)
            decision = review_policy.resolve(checkout, root, code_rev=code_rev, hub_rev=hub_rev,
                                             gate="phase", caller=front.get("runtime"), paths=touched)
            missing = review_policy.missing(decision, path.parent / f"phase-{n}", task.path,
                                            heads={str(checkout): commit})
            if missing:
                errors.append(f"phase {n} lacks current evidence for {', '.join(missing)}")
            previous = commit
        decisions, heads = task_report.closeout_decisions(root, checkout, code_rev, hub_rev, path, front,
                                                          task.path, ("final", "closeout"))
        for decision in decisions:
            gate = decision["gate"]
            obligations = review_policy.missing(decision, path.parent, task.path, heads=heads)
            if obligations:
                errors.append(f"{label} {gate} lacks current passing evidence for {', '.join(obligations)}; "
                              "use at review-policy --record after the independent review")
            errors.extend(item for item in decision["blockers"] if "changed after" in item)
    return errors


def check_state(path: Path, task: Task, root: Path, final: bool = False) -> tuple[list[str], list[str]]:
    """Validate phase references and, at the end of the run, their required review evidence."""
    errors: list[str] = []
    warnings: list[str] = []
    lines = read_lines(path)
    rel = path.relative_to(root).as_posix()
    if len(lines) > STATE_MAX_LINES:
        warnings.append(f"{rel} has {len(lines)} lines (keep it under {STATE_MAX_LINES}: it is read every phase)")
    if not lines or lines[0].strip() != "---":
        errors.append(f"{rel}: missing frontmatter (first line must be ---)")
        return errors, warnings
    try:
        end = lines.index("---", 1)
    except ValueError:
        errors.append(f"{rel}: frontmatter is not closed with ---")
        return errors, warnings
    front: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            errors.append(f"{rel}: bad frontmatter line {line!r}")
            continue
        key, _, value = line.partition(":")
        front[key.strip()] = value.strip()
    for key in STATE_KEYS:
        if key not in front:
            errors.append(f"{rel}: frontmatter is missing `{key}`")
    if front.get("task") not in (None, task.taskid):
        errors.append(f"{rel}: frontmatter task {front['task']!r} does not match {task.taskid}")
    if front.get("runtime") not in (None, *RUNTIMES):
        errors.append(f"{rel}: runtime must be one of {', '.join(RUNTIMES)}")
    current = front.get("current_phase", "")
    if current and not (current.isdigit() and 1 <= int(current) <= max(len(task.phases), 1)):
        errors.append(f"{rel}: current_phase {current!r} is outside 1..{len(task.phases)}")

    rows: list[list[str]] = []
    ledger: list[str] = []
    for line in lines[end + 1:]:
        if line.startswith("|"):
            cells = mdtables.split_table_row(line)
            if cells and cells[0].isdigit():
                rows.append(cells)
        elif line.strip() and not line.startswith("#"):
            ledger.append(line)
    if len(rows) != len(task.phases):
        errors.append(f"{rel}: {len(rows)} phase row(s) but the task has {len(task.phases)} phase(s)")
    code_repo = front.get("code_repo") or ""
    code = code_checkout(front, root).resolve()
    code_ok = code.is_dir() and (code / ".git").exists()
    if code_repo and not code_ok and not final:
        warnings.append(f"{rel}: code_repo {code_repo!r} is not a git checkout; phase commits not verified")
    commit_root = code if code_repo and code_ok else root  # phase commits live in the code checkout
    qualified = {c[7].partition("@")[0] for c in rows if len(c) >= 9 and "@" in c[7]}
    if qualified or final:
        lib = str(os.environ.get("AT_CORE_LIB", Path(__file__).resolve().parents[4] / "agents-core" / "lib"))
        if lib not in sys.path:
            sys.path.insert(0, lib)
    if final:
        try:
            import repo_reach
        except ImportError as exc:
            errors.append(f"{rel}: cannot check the sibling repos: {exc}")
        else:
            missing = repo_reach.gaps(root, task.path.read_text(encoding="utf-8", errors="replace"))
            if missing:
                errors.append(repo_reach.message(task.taskid, missing))
    try:
        checkouts = qualified_checkouts(root, code, task, qualified) if qualified else {}
    except (ImportError, OSError, ValueError) as exc:
        errors.append(f"{rel}: cannot resolve qualified phase commits: {exc}")
        checkouts = {}
    phases: dict[Path, list[tuple[str, str]]] = {}
    for cells in rows:
        n = cells[0]
        if len(cells) < 9:
            errors.append(f"{rel}: phase {n} row has {len(cells)} cells, expected 9")
            continue
        status, spec, quality, security, commit = cells[1], cells[3], cells[4], cells[5], cells[7]
        if status not in STATUSES:
            errors.append(f"{rel}: phase {n} status {status!r} is not one of {', '.join(STATUSES)}")
        for label, cell in (("Spec", spec), ("Quality", quality), ("Security", security)):
            if cell not in VERDICTS:
                errors.append(f"{rel}: phase {n} {label} cell {cell!r} must be one of {', '.join(VERDICTS)}")
        if commit not in ("—", "-", ""):
            slug, sep, sha = commit.partition("@")
            checkout = checkouts.get(slug) if sep else commit_root
            sha = sha if sep else commit
            if checkout is None:
                errors.append(f"{rel}: phase {n} commit {commit} not verified: "
                              f"declare {slug!r} in Repos and map its checkout in .local/repos.map")
            elif sep and not re.fullmatch(r"[a-fA-F0-9]{4,64}", sha):
                errors.append(f"{rel}: phase {n} commit {commit} must contain a hexadecimal SHA")
            else:
                found = git_has_commit(checkout, sha)
                if found is None:
                    (errors if sep else warnings).append(
                        f"{rel}: phase {n} commit {commit} not verified ({checkout} is not a git repository)")
                elif not found:
                    location = "this repository" if checkout == root else f"the code checkout {checkout}"
                    errors.append(f"{rel}: phase {n} commit {commit} does not exist in {location}")
                elif status == "committed":
                    phases.setdefault(checkout, []).append((n, sha))
        if status == "committed" and commit in ("—", "-", ""):
            errors.append(f"{rel}: phase {n} is committed but has no commit SHA")
    if final and any(c[1] == "committed" for c in rows if len(c) >= 9):
        if not code_ok:  # fail closed: an unreadable code checkout must not skip the peer requirement
            errors.append(f"{rel}: code_repo {code_repo!r} is not a git checkout, so the peer requirement cannot be checked")
        else:
            try:
                errors.extend(f"{rel}: {item}" for item in final_review_errors(
                    path, task, root, front, ledger, code, phases, checkouts))
            except (ImportError, OSError, ValueError) as exc:
                errors.append(f"{rel}: cannot validate review evidence: {exc}")
    for line in ledger:
        if not line.startswith((*LEDGER_PREFIXES, "Created:")) or (line.startswith("Phase ") and not re.match(r"^Phase \d+:", line)):
            errors.append(f"{rel}: ledger line must start with `Phase N:`, `Ruling:`, `Decision:`, `Interface:`, `Note:` "
                          f"or a merge line (`PR:`, `Merge pending:`, `Merged:`, `Stack:`, `Verified:`): {line!r}")
    return errors, warnings


# ---- commands ----------------------------------------------------------------

def load_task(root: Path, taskid: str) -> Task:
    path = Generator(root, check_mode=False).find_task_path(taskid)
    if path is None:
        raise SystemExit(err(f"no task file found for '{taskid}' under docs/tasks_manager/_todos"))
    return parse_task(taskid, path.resolve())


def err(message: str, code: int = 1) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def write_out(path: Path | None, content: str, force: bool, label: str) -> int:
    if path is None:
        sys.stdout.write(content)
        return 0
    if path.exists() and not force:
        return err(f"{label} already exists: {path} (pass --force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(path)
    return 0


def out_refusal(path: Path, root: Path) -> str:
    """Why `--out` may not write `path`, or "". Symlinks resolve first (the file may not exist yet): the target
    must sit inside this task tree's run folders or its `.local/`, joined to the resolved root so a `_runs` or
    `.local` link cannot leave it, and never in the run-guard directory or under `.git`."""
    target, real = path.resolve(), root.resolve()
    guard = Path(os.environ.get("AGENTS_RUN_GUARD_DIR") or os.path.join(
        os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state"),
        "agents-template", "run-guard")).resolve()
    if not target.is_relative_to(guard) and ".git" not in target.parts:
        for runs in (RUNS_DIR, Path("docs/_plans/_runs"), Path(".local")):
            if target.is_relative_to(real / runs):
                return ""
    return f"--out must name a file under {RUNS_DIR.as_posix()}/, docs/_plans/_runs/ or .local/ (got {path})"


# What a hand-written implementer brief states, one labelled line each. A generated brief carries the same through its
# phase checklist, the Report contract and the dispatch prompt, so it passes as it is.
BRIEF_LINES = (
    ("Scope fence", "the files and directories the worker may change"),
    ("Out of scope", "what it must leave alone, even when it looks related"),
    ("Delete", "the code, tests and fixtures this change makes obsolete, or `none`"),
    ("Size", "the added lines you expect, runtime code and tests apart, so the report's diff stat has a measure"),
    ("Check", "the targeted test command with its expected seconds, never the full suite"),
    ("Report", "the path of the report file (`Report:` or `Report path:`)"),
)
BRIEF_MAX_LINES = 150  # a longer brief pastes what a path would carry
PLACEHOLDER = re.compile(r"^(<[^>]*>|\.\.\.|…|tbd|todo|\?+)$", re.IGNORECASE)
# a check that points back instead of naming the command: the worker rebuilds it from memory and gets it wrong
BACK_REFERENCE = re.compile(r"\b(as before|same as (before|last|earlier|the last)|as last time|the usual|like before)\b", re.IGNORECASE)
# a fix-round brief (it names its findings file) and a `Check:` that runs everything: the suite runs once per task
FIX_BRIEF = re.compile(r"\bfix round\b|\bfindings-\w+\.md\b", re.IGNORECASE)
WHOLE_SUITE = re.compile(r"\b(full|whole|entire|complete)\s+(test\s+)?suite\b|\brun-all\b|\ball tests\b|"
                         r"^(python3? -m )?pytest( -[a-z]+| -n \d+| \.| tests?/?)*$|^at check( --base \S+)?$|^(make|npm|yarn|pnpm) (run )?(test|check)$|^(cargo|go) test( \./\.\.\.)?$",
                         re.IGNORECASE)
TIME_ESTIMATE = re.compile(r"\s*\(~\s*\d+(\.\d+)?\s*(s|sec|min|m)\)\s*$", re.IGNORECASE)
LEASE_RUN = re.compile(r"^at lease run\s+\S+\s+(?:.*?\s)?--\s+", re.IGNORECASE)
CHECK_LINE = re.compile(r"^\s*(?:[-*]\s+)?\**Checks?\**\s*:\**\s*(.*)$", re.IGNORECASE)


def whole_suite_check(text: str) -> bool:
    """True when any `Check:` line runs everything: its `(~N s)` estimate and an `at lease run <res> --` wrapper are
    set aside first."""
    for line in text.splitlines():
        m = CHECK_LINE.match(line)
        if m:
            cmd = TIME_ESTIMATE.sub("", m.group(1).strip().strip("`").strip()).strip().strip("`").strip()
            cmd = LEASE_RUN.sub("", cmd).strip().strip("`").strip()
            if WHOLE_SUITE.search(cmd):
                return True
    return False


# a resource one holder at a time: the brief says how it is held, not only that it is single
ONE_AT_A_TIME = re.compile(r"\b(one|only one|a single)\b[^.\n]{0,40}\bat a time\b", re.IGNORECASE)


def brief_gaps(text: str) -> list[str]:
    """What a hand-written brief lacks, one line each; [] when it is complete or generated."""
    lines = text.splitlines()
    fix_suite = ("`Check:` is a whole-suite command in a fix-round brief: name the tests of the fix; the suite runs "
                 "once per task, before the push")
    if lines and lines[0].startswith("# Brief — ") and any(line.startswith("Generated: ") and "`at task brief " in line for line in lines[:8]):
        return [fix_suite] if FIX_BRIEF.search(text) and whole_suite_check(text) else []  # a generated brief passes otherwise
    gaps = []
    for label, meaning in BRIEF_LINES:
        names = ("Report", "Report path", "Report file") if label == "Report" else (label, label + "s") if label == "Check" else (label,)
        found = None
        for i, line in enumerate(lines):
            m = re.match(r"^\s*(?:[-*]\s+|#{1,6}\s+)?\**(%s)\**\s*:?\**\s*(.*)$" % "|".join(re.escape(n) for n in names), line, re.IGNORECASE)
            if not m or (not line.lstrip().startswith("#") and ":" not in line):
                continue
            value = m.group(2).strip().strip("`").strip()
            if not value:  # a heading or a bare label: the value is the next non-empty line
                value = next((nxt.strip() for nxt in lines[i + 1:i + 4] if nxt.strip()), "")
                if value.startswith("#"):
                    value = ""
            found = value
            if found and not PLACEHOLDER.match(found):
                break
        if label == "Check" and found and BACK_REFERENCE.search(found):
            gaps.append("`Check:` points back instead of naming the command: copy it as it last ran green, with its "
                        "image, mounts, environment and extra packages")
        if label == "Check" and found and FIX_BRIEF.search(text) and whole_suite_check(text):
            gaps.append(fix_suite)
        if found is None:
            gaps.append(f"no `{label}:` line: {meaning}")
        elif not found or PLACEHOLDER.match(found):
            gaps.append(f"`{label}:` is empty or a placeholder: {meaning}")
    if ONE_AT_A_TIME.search(text) and "at lease" not in text:
        gaps.append("a one-at-a-time resource without `at lease`: wrap its command in `at lease run <resource> -- <command>`, "
                    "so other sessions wait for it too")
    if len(lines) > BRIEF_MAX_LINES:
        gaps.append(f"{len(lines)} lines, limit {BRIEF_MAX_LINES}: point at the task, plan or diff by path and heading instead of pasting it")
    return gaps


def cmd_brief_check(path: Path) -> int:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return err(f"cannot read the brief {path}: {exc.strerror}", code=2)
    gaps = brief_gaps(text)
    for gap in gaps:
        print(f"brief: {gap}")
    print(f"brief: {path}: " + (f"{len(gaps)} gap(s); fix them before the dispatch" if gaps else "ok"))
    return 1 if gaps else 0


def cmd_brief(args: argparse.Namespace, root: Path) -> int:
    if args.check:
        if args.task_id or args.phase is not None or args.out or args.force:
            return err("`at task brief --check FILE` takes the brief file and nothing else", code=2)
        return cmd_brief_check(Path(args.check))
    if not args.task_id or args.phase is None:
        return err("usage: at task brief <TASK_ID> --phase N [--out PATH] [--force] | at task brief --check FILE", code=2)
    task = load_task(root, args.task_id)
    if not task.phases:
        return err(f"{task.path.name} has no `#### Phase` headings")
    if not 1 <= args.phase <= len(task.phases):
        return err(f"--phase {args.phase} is outside 1..{len(task.phases)} for {task.taskid}", code=2)
    out = None if args.out == "-" else (Path(args.out) if args.out else root / RUNS_DIR / task.taskid / f"phase-{args.phase}" / "brief.md")
    if out is not None and (why := out_refusal(out, root)):
        return err(why, code=2)
    if out is not None and out.is_file() and args.force:  # --force replaces a brief, never a review, verdict or pack
        with out.open(encoding="utf-8", errors="replace") as old:
            if not old.readline().startswith("# Brief — "):
                return err(f"--force only overwrites an existing brief; {out} is not one", code=2)
    return write_out(out, render_brief(task, args.phase, root), args.force, "brief")


def cmd_run_state(args: argparse.Namespace, root: Path) -> int:
    if args.action in ("set", "show"):
        import task_state  # next to this file
        return (task_state.cmd_set if args.action == "set" else task_state.cmd_show)(args, root)
    task = load_task(root, args.task_id)
    state = root / RUNS_DIR / task.taskid / "state.md"
    if args.action == "init":
        if not task.phases:
            return err(f"{task.path.name} has no `#### Phase` headings")
        if args.base.startswith("-"):  # base_rev reaches `git diff` later: a revision, never an option
            return err(f"--base must be a revision, not an option: {args.base}", code=2)
        return write_out(state, render_state(task, root, args), args.force, "run state")
    if not state.is_file():
        return err(f"no run state at {state.relative_to(root).as_posix()} (run: at task run-state init {task.taskid})")
    errors, warnings = check_state(state, task, root, final=args.final)
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    if errors:
        print(f"Run state validation failed: {len(errors)} issue(s).", file=sys.stderr)
        return 1
    print(f"OK run state valid ({len(task.phases)} phase(s))")
    return 0


def cmd_log(args: argparse.Namespace, root: Path) -> int:
    import task_state
    return task_state.cmd_log(args, root)


def cmd_tick(args: argparse.Namespace, root: Path) -> int:
    import task_state
    return task_state.cmd_tick(args, root)


def cmd_waves(args: argparse.Namespace, root: Path) -> int:
    import task_waves  # next to this file
    extra = [f"{flag}={v}" for flag, v in (("--done", args.done), ("--running", args.running), ("--parked", args.parked)) if v is not None]
    return task_waves.main([args.task_id, *extra], root)


def cmd_restore(args: argparse.Namespace, root: Path) -> int:
    import maintenance_restore
    return maintenance_restore.cmd_restore(args, root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="at task", description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", default=".", help="repository root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_brief = sub.add_parser("brief", help="write phase N of a task as a self-contained implementer brief")
    p_brief.add_argument("task_id", nargs="?")
    p_brief.add_argument("--phase", type=int)
    p_brief.add_argument("--check", metavar="FILE", help="read a hand-written brief and list the lines it lacks (exit 1)")
    p_brief.add_argument("--out", help="output path, or - for stdout (default: _runs/<ID>/phase-N/brief.md)")
    p_brief.add_argument("--force", action="store_true", help="overwrite an existing brief")
    p_brief.set_defaults(func=cmd_brief)

    p_waves = sub.add_parser("waves", help="print a task's start waves, merge order and the Execution: line it should carry")
    p_waves.add_argument("task_id")
    p_waves.add_argument("--done", help="refill: finished units (P1,P2 or child ids); prints the units now ready to start")
    p_waves.add_argument("--running", help="refill: units already started and not done")
    p_waves.add_argument("--parked", help="refill: parked units; never ready, and their dependants stay blocked")
    p_waves.set_defaults(func=cmd_waves)

    p_restore = sub.add_parser("restore", help="read one local maintenance checkpoint (8 KiB maximum)")
    p_restore.add_argument("task_id")
    p_restore.set_defaults(func=cmd_restore)

    p_state = sub.add_parser("run-state", help="init | check | set | show the _runs/<ID>/state.md resume map")
    p_state.add_argument("action", choices=("init", "check", "set", "show"))
    p_state.add_argument("task_id")
    p_state.add_argument("--base", default="unknown", help="base git revision (init)")
    p_state.add_argument("--branch", default="unknown", help="branch name (init)")
    p_state.add_argument("--work-mode", default="default-branch", help="resolved work mode (init)")
    p_state.add_argument("--autonomy", default="L3", help="resolved autonomy level (init)")
    p_state.add_argument("--code-repo", default="", help="checkout holding the code diff when it is not this one: "
                         "path or absolute path (init; default: this checkout)")
    p_state.add_argument("--final", action="store_true", help="the run is at its end: also require "
                         "final-review-peer.md when the code checkout requires a peer (check)")
    p_state.add_argument("--runtime", choices=RUNTIMES, default="inline", help="dispatch runtime (init)")
    p_state.add_argument("--force", action="store_true", help="overwrite an existing state.md (init)")
    p_state.add_argument("--phase", type=int, help="the phase row to edit (set)")
    for name in ("status", "attempt", "spec", "quality", "security", "open", "commit", "agent"):
        p_state.add_argument(f"--{name}", help=f"new value of the row's {name} cell (set)")
    p_state.add_argument("--verdict", help="PASS | FAIL | n/a | —: sets Spec and Quality together (set)")
    p_state.add_argument("--current-phase", type=int, help="new current_phase (set)")
    p_state.add_argument("--note", help="append a `Note:` line (set)")
    p_state.add_argument("--line", action="append", help="append a ledger line, e.g. `Ruling: ...` (set; repeatable)")
    p_state.set_defaults(func=cmd_run_state)

    p_log = sub.add_parser("log", help="append a stamped line to the task file's execution log")
    p_log.add_argument("task_id")
    p_log.add_argument("text", nargs="+")
    p_log.set_defaults(func=cmd_log)

    p_tick = sub.add_parser("tick", help="tick a phase's boxes (--phase N) or the acceptance criteria (--acceptance)")
    p_tick.add_argument("task_id")
    p_tick.add_argument("--phase", type=int)
    p_tick.add_argument("--acceptance", action="store_true")
    p_tick.add_argument("--criterion", type=int, help="tick only box K (1-based) of that scope")
    p_tick.add_argument("--note", help="text for the execution-log line")
    p_tick.set_defaults(func=cmd_tick)
    from maintenance_check import cmd_wait
    waiter = sub.add_parser("wait-check", help="observe one committed scripted translation or documentation check result")
    waiter.add_argument("task_file", help="repository-relative task file at the pinned base")
    waiter.add_argument("--phase", required=True, type=int)
    waiter.add_argument("--gate", required=True, help="recorded phase gate ID")
    waiter.add_argument("--base", required=True, help="full base commit of that gate")
    waiter.add_argument("--timeout", type=int, default=0, help="seconds to wait (0..3600, default 0)")
    waiter.set_defaults(func=cmd_wait)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    if getattr(args, "check", None) and args.command == "brief":
        return cmd_brief(args, root)  # a brief file is checked where it lies; a plan-only run has no task tree
    if not (root / "docs" / "tasks_manager").is_dir():
        return err(f"{root} has no docs/tasks_manager (run: at init --with-tasks)", code=2)
    try:
        return args.func(args, root)
    except SystemExit as exc:  # raised by load_task with the exit code
        return int(exc.code or 1)


if __name__ == "__main__":
    sys.exit(main())
