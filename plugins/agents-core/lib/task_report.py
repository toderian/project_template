"""`at task report <TASK-ID>... [--since REV]` -- the morning report of a run, one file per task.

Writes docs/tasks_manager/_reports/<date>-<TASK-ID>.md, a function of the run's ledger, not of HEAD:
"Commits" lists the commits recorded in the phase rows of state.md, in row order; `--since REV` adds
a section "Commits since REV" (`REV..HEAD`, first-parent, leaving out commits that touch only
`_reports/`), which depends on HEAD by request. <date> is the commit date of `base_rev` (for an archived
task without a run directory: the `Base: <rev>` line of its completion summary, else `--since`; with
neither, exit 2). No clock, no absolute paths, git config neutralised: a rerun is byte-identical.
Exit 0 on success, 2 on usage, input or filesystem errors. Imported by lib/at.py.

`at task status [<ID>...]` (status_main) prints one line per open run, with no model call: every state.md
under docs/tasks_manager/_runs/ and docs/_plans/_runs/ plus the `state` lines of run-guard markers armed in
this repo, kept when a row is not `committed`.

"Needs you" is what is open now: rows that are `parked` or `blocked`, each with its ledger lines
(`Phase N: ...`, `Note: parked phase N: ...` or, in a run not marked unattended, `Note: blocked phase N: ...`,
with the reason and the kept worktree path), and `Note: parked: <question>` lines while some row is
not `committed`. In a task that is not archived, every other row that is not `committed` (a run that aborted
before or during the phase) is listed with its status and the last `Note: run aborted: <reason>` line. Once every row is committed, or the task is archived, parked notes are history
("Parked during the run"). `Decision:`, `Ruling:` and parked notes are copied verbatim.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from task_run import State

TASKS = "docs/tasks_manager"
REPORTS = f"{TASKS}/_reports"
ID_RE = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
HEX_RE = re.compile(r"[0-9a-f]{4,40}")
KEPT = re.compile(r"(Decision|Ruling):|Note: (parked|blocked)")
USAGE = "usage: at task report <TASK-ID>... [--since <rev>]"
PLANS_RUNS = "docs/_plans/_runs"
MARKER_SIDE = re.compile(r"\.(status|count|watch|sent|arm)(\.|$)")  # side files next to a run-guard marker
# user config must not change the output
GIT = ["git", "-c", "core.quotePath=false", "-c", "i18n.logOutputEncoding=UTF-8", "-c", "log.showSignature=false"]


class ReportError(Exception):
    pass


def git(repo: Path, *args: str) -> str:
    p = subprocess.run([*GIT, *args], cwd=repo, capture_output=True, check=False)
    if p.returncode:
        raise ReportError(f"git {args[0]} failed: {p.stderr.decode('utf-8', 'replace').strip() or 'exit ' + str(p.returncode)}")
    return p.stdout.decode("utf-8", "replace")


def resolve(repo: Path, rev: str, what: str) -> str:
    if not rev or rev.startswith("-"):
        raise ReportError(f"{what}: not a revision: {rev!r}")
    try:
        return git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}").strip()
    except ReportError:
        raise ReportError(f"{what}: unknown revision {rev!r}") from None


def find_task(repo: Path, taskid: str) -> tuple[Path | None, bool, bool]:
    """The task file (`_todos` first), whether it is archived, whether both places hold it."""
    hits = [sorted((repo / TASKS / sub).glob(f"{taskid}[-_]*.md")) for sub in ("_todos", "_todos_archived")]
    live, old = (h[0] if h else None for h in hits)
    return live or old, live is None and old is not None, live is not None and old is not None


def clean(raw: str) -> str:
    return re.sub(r"^\s*[-*]\s+", "", raw).rstrip()


def commit_of(row: list[str]) -> str:
    return row[7] if len(row) > 7 else ""


def build(repo: Path, taskid: str, since_arg: str | None) -> tuple[str, str]:
    """Return (file name, content) for one task."""
    path, archived, both = find_task(repo, taskid)
    sp = repo / TASKS / "_runs" / taskid / "state.md"
    if path is None and not sp.is_file():
        raise ReportError(f"{taskid}: no task file and no run state")
    if not sp.is_file() and not archived:
        raise ReportError(f"{taskid}: no run state and the task is not archived")
    text = path.read_text(encoding="utf-8", errors="replace") if path else ""
    m = re.search(r"^## Completion summary[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    summary = [clean(x) for x in m.group(1).split("\n")] if m else []
    st = None
    if sp.is_file():
        try:
            st = State(sp)
        except (ValueError, IndexError) as exc:
            raise ReportError(f"{taskid}: unreadable run state ({exc})") from None
    rows = st.rows if st else []
    if any(len(r) < 8 for r in rows):
        raise ReportError(f"{taskid}: unreadable run state (a phase row has fewer than 8 cells)")
    ledger = [clean(x) for x in st.ledger] if st else []
    base_arg = st.front.get("base_rev", "") if st else next((x[5:].strip() for x in summary if x.startswith("Base:")), "")
    anchor = resolve(repo, base_arg, f"{taskid} base_rev") if st or base_arg else ""
    since = resolve(repo, since_arg, "--since") if since_arg else ""
    if not (anchor or since):
        raise ReportError(f"{taskid}: no run state to date the report; add a `Base: <rev>` line to the "
                          "task's completion summary or pass --since <rev>")
    date = git(repo, "show", "-s", "--format=%cs", anchor or since).strip()

    status = {r[0]: r[1] for r in rows}
    open_ = not archived and any(s != "committed" for s in status.values())
    needs, hist, notes, explained = [], [], [], set()
    for r in rows:
        if r[1] in ("parked", "blocked"):
            needs.append(f"- Phase {r[0]} is {r[1]}")
            why = [x for x in ledger if re.match(rf"(Phase {r[0]}:|Note: (parked|blocked) phase {r[0]}\b)", x)]
            needs += [f"  - {x}" for x in why]
            explained.update(why)
    stuck = [r for r in rows if open_ and r[1] not in ("committed", "parked", "blocked")]  # no row note says why
    if stuck:
        needs += [f"- Phase {r[0]} is {r[1]}" for r in stuck]
        needs += [f"  - {x}" for x in ledger[::-1] if x.startswith("Note: run aborted")][:1]
    for x in dict.fromkeys(x for x in ledger + summary if KEPT.match(x)):
        if KEPT.match(x).group(2):
            pm = re.match(r"Note: (?:parked|blocked) phase (\d+)\b", x)
            live = open_ and not (pm and status.get(pm.group(1)) == "committed")
            if x not in explained:
                (needs if live else hist).append(f"- {x}")
        else:
            notes.append(f"- {x}")

    out = [f"# Morning report: {taskid}", "", "## Needs you", ""] + (needs or ["Nothing open."])
    sm = re.search(r"^\|\s*Status\s*\|\s*([^|]*?)\s*\|", text, re.M)
    out += ["", "## Task", "", f"Status: {sm.group(1) if sm else 'no task file' if path is None else 'unknown'}"]
    out += [f"Source: {'run state' if rows else 'completion summary of the archived task'}"]
    if both:
        out += ["Also present in _todos_archived; reported from _todos."]
    if rows:
        out += ["", "| Phase | Status | Spec | Quality | Security | Open | Commit |", "|---|---|---|---|---|---|---|"]
        out += ["| " + " | ".join(r[:2] + r[3:8]) + " |" for r in rows]
    out += ["", "## Decisions, rulings and notes", ""] + (notes or ["None."])
    out += ["", "## Parked during the run", ""] + (hist or ["None."])
    out += ["", "## Commits", ""]
    lines, missing = [], False
    for r in rows:
        sha = commit_of(r).strip("`").lower()
        if HEX_RE.fullmatch(sha):
            try:
                lines.append(f"- {sha} {git(repo, 'show', '-s', '--format=%s', '--end-of-options', sha + '^{commit}').strip()}")
            except ReportError:
                lines.append(f"- {sha}")
                missing = True
    out += lines or ["None recorded."]
    if missing:
        out += ["", "Some commits have no subject: they are not in this repository (`code_repo` or rewritten history)."]
    if since:
        log = git(repo, "log", "--first-parent", "--format=%H%x09%s", f"{since}..HEAD", "--", ".", f":(exclude){REPORTS}")
        out += ["", f"## Commits since {since_arg} (depends on HEAD)", ""]
        out += [f"- {h[:12]} {s}" for h, _, s in (ln.partition("\t") for ln in log.splitlines())] or ["None."]
    return f"{date}-{taskid}.md", "\n".join(out) + "\n"


def target_dir(repo: Path, name: str) -> Path:
    """The report directory, refusing symlinks on the way and a target that is not a regular file."""
    d = repo
    for part in REPORTS.split("/"):
        d = d / part
        if d.is_symlink():
            raise ReportError(f"{d.relative_to(repo)} is a symlink")
    target = d / name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ReportError(f"{REPORTS}/{name} is not a regular file")
    return d


def write(repo: Path, name: str, content: str) -> None:
    d = target_dir(repo, name)
    d.mkdir(parents=True, exist_ok=True)
    target = d / name
    if target.exists():
        mode = stat.S_IMODE(target.stat().st_mode)
    else:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".report-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main(argv: list[str], repo: Path) -> int:
    ids, since, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--since" and i + 1 < len(argv):
            since, i = argv[i + 1], i + 2
        elif argv[i].startswith("-"):
            print(USAGE, file=sys.stderr)
            return 2
        else:
            ids.append(argv[i])
            i += 1
    bad = [t for t in ids if not ID_RE.fullmatch(t)]
    if not ids or bad:
        print(f"ERROR: bad task id {bad[0]!r}\n{USAGE}" if bad else USAGE, file=sys.stderr)
        return 2
    try:
        files = [build(repo, t, since) for t in dict.fromkeys(ids)]
        for name, _ in files:
            target_dir(repo, name)
        for name, content in files:
            write(repo, name, content)
            print(f"{REPORTS}/{name}")
    except (ReportError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


# ---- at task status ------------------------------------------------------------

def printable(text: str) -> str:
    """Drop control and other non-printable characters: a session can write state.md and .status, and their text
    reaches a terminal (and the status line)."""
    return "".join(c for c in text if c.isprintable())


def marker_rows(marker: Path) -> list[list[str]]:
    """The tab-split lines of a run-guard marker (hooks/run-guard.sh documents them); [] for anything else."""
    if MARKER_SIDE.search(marker.name) or not marker.is_file():
        return []
    try:
        rows = [x.split("\t") for x in marker.read_text(errors="replace").split("\n") if x]
    except OSError:
        return []
    return rows if all(r[0] in ("task", "state", "meta") and len(r) > 1 for r in rows) else []


def marker_stop(marker: Path) -> tuple[float, str, str] | None:
    """(mtime, kind, text) of the last stop the Stop hook let through, from `<marker>.status`."""
    p = marker.with_name(marker.name + ".status")
    try:
        kv = dict(x.partition("=")[::2] for x in p.read_text(errors="replace").split("\n") if "=" in x)
        return p.stat().st_mtime, printable(kv.get("kind", "")), printable(kv.get("text", ""))
    except OSError:
        return None


def marker_ids(rows: list[list[str]]) -> list[str]:
    return [r[2] if r[0] == "task" else Path(r[1]).parent.name for r in rows
            if (r[0] == "state" and len(r) > 1) or (r[0] == "task" and len(r) > 2)]  # a malformed line is skipped


def status_main(argv: list[str], repo: Path, guard: Path) -> int:
    if any(a.startswith("-") for a in argv):
        print("usage: at task status [<TASK-ID|run id>...]", file=sys.stderr)
        return 2
    repo = repo.resolve()
    markers = []
    try:
        entries = sorted(guard.iterdir()) if guard.is_dir() else []
    except OSError:  # an unreadable guard dir hides only the marker runs
        entries = []
    for m in entries:
        rows = marker_rows(m)
        cwd = next((Path(r[2]) for r in rows if r[0] == "meta" and r[1] == "cwd" and len(r) > 2), None)
        if cwd and (cwd == repo or repo in cwd.parents):
            markers.append((m, rows))
    paths = sorted((repo / TASKS / "_runs").glob("*/state.md")) + sorted((repo / PLANS_RUNS).glob("*/state.md"))
    # a marker `state` path counts only as a state.md inside this repo or one of its worktrees
    try:
        roots = [Path(x[9:]).resolve() for x in git(repo, "worktree", "list", "--porcelain").split("\n") if x.startswith("worktree ")]
    except ReportError:
        roots = []
    roots = [repo] + roots
    paths += [Path(r[1]) for _, rows in markers for r in rows if r[0] == "state" and Path(r[1]).name == "state.md"]
    shown = 0
    for sp in dict.fromkeys(p.resolve() for p in paths if p.is_file()):
        root = next((x for x in roots if x in sp.parents), None)
        if root is None:
            continue
        rid = sp.parent.name
        if argv and rid not in argv:
            continue
        try:
            st = State(sp)
        except (OSError, ValueError, IndexError):
            print(printable(f"{rid} · unreadable state.md ({sp.relative_to(root)})"))
            shown += 1
            continue
        todo = [r for r in st.rows if len(r) > 1 and r[1] != "committed"]
        if not todo:
            continue
        parts = [rid, f"{len(st.rows) - len(todo)}/{len(st.rows)} committed", f"phase {todo[0][0]} {todo[0][1]}"]
        parts += [printable(x)[:80] for x in reversed(st.ledger) if x.startswith("Note:")][:1]
        mine = [m for m, rows in markers if any((r[0] == "task" and r[2:3] == [rid])
                                                or (r[0] == "state" and Path(r[1]).resolve() == sp) for r in rows)]
        stops = [s for s in map(marker_stop, mine) if s and s[1] and s[1] != "DONE"]
        if stops:
            _, kind, text = max(stops)
            parts.append(f"{kind} {text[:80]}".rstrip())
        print(printable(" · ".join(parts)))
        shown += 1
    if not shown:
        print("no open run")
    return 0
