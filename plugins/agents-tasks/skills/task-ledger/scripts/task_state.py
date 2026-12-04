"""Edit a run's state.md and its task file by command: `at task run-state set|show`, `at task log`, `at task tick`.

Called from task_brief.py. Every write holds an flock on the file, leaves a file that `run-state check`
accepts (a state.md write is rolled back when it adds an error) and refuses with one line and exit 2 on a
row, phase or box that does not exist. Python 3 stdlib only.
"""
from __future__ import annotations

import argparse
import fcntl
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import mdtables
import task_brief as tb

ROW_FIELDS = {"status": 1, "attempt": 2, "spec": 3, "quality": 4, "security": 5, "open": 6, "commit": 7, "agent": 8}  # cell index
BOX = "- [ ]"


class Refused(Exception):
    pass


@contextmanager
def locked(path: Path):
    """Hold an exclusive flock on `path` while the caller reads, edits and writes it."""
    with path.open("r+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield fh


def read_all(fh) -> str:
    fh.seek(0)
    return fh.read()


def write_all(fh, text: str) -> None:
    fh.seek(0)
    fh.truncate()
    fh.write(text)
    fh.flush()


TASK_ID_RE = re.compile(r"[A-Z][A-Z0-9]*-\d+")  # the id pattern task_run preflight uses; the id is globbed into a path
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def load_task(root: Path, taskid: str) -> tb.Task:
    if not TASK_ID_RE.fullmatch(taskid):
        raise SystemExit(refuse(f"task id {taskid!r} must look like ABC-123"))
    return tb.load_task(root, taskid)


def live_run(runs: Path) -> str | None:
    """The pid in `_runs/<ID>/lock` when that process is alive (`<pid> <host> <started>`), else None."""
    try:
        pid = int((runs / "lock").read_text(encoding="utf-8").split()[0])
        os.kill(pid, 0)
    except (OSError, ValueError, IndexError):
        return None
    return str(pid)


def sync_ledger(root: Path) -> None:
    """Refresh _active.md and area blocks, which carry the dates and done/total counts these writes change."""
    sync = Path(__file__).resolve().parent / "sync_todo_ledgers.py"
    done = subprocess.run([sys.executable, str(sync), "--root", str(root)], capture_output=True, text=True)
    if done.returncode:
        print("WARNING: ledger sync failed; run `at ledger sync`", file=sys.stderr)


def refuse(message: str) -> int:
    return tb.err(message, code=2)


def _core_task_run():
    """The tick helpers live in agents-core `task_run`; reach them the way `check_state` reaches core modules."""
    lib = str(os.environ.get("AT_CORE_LIB", Path(__file__).resolve().parents[4] / "agents-core" / "lib"))
    if lib not in sys.path:
        sys.path.insert(0, lib)
    try:
        import task_run
    except ImportError as exc:
        raise Refused(f"agents-core is needed for this command ({exc})") from exc
    return task_run


# ---- run-state set / show ----------------------------------------------------------------

def _split_state(text: str) -> tuple[list[str], int, int]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        raise Refused("state.md has no frontmatter")
    return lines, 0, lines.index("---", 1)


def _row_index(lines: list[str], end: int, n: int) -> int:
    for i in range(end + 1, len(lines)):
        if lines[i].startswith("|"):
            cells = mdtables.split_table_row(lines[i])
            if cells and cells[0] == str(n):
                return i
    raise Refused(f"no phase {n} row in state.md")


def _error_set(path: Path, task: tb.Task, root: Path) -> set[str]:
    return set(tb.check_state(path, task, root)[0])


def apply_set(text: str, args: argparse.Namespace, stamp: str) -> tuple[str, str]:
    """The state.md text after the requested edits, and the new row."""
    lines, _, end = _split_state(text)
    i = _row_index(lines, end, args.phase)
    cells = mdtables.split_table_row(lines[i])
    if len(cells) != 9:
        raise Refused(f"phase {args.phase} row has {len(cells)} cells, expected 9")
    for name, col in ROW_FIELDS.items():
        value = getattr(args, name, None)
        if value is not None:
            cells[col] = str(value)
    for value in cells:
        if CONTROL_RE.search(value):
            raise Refused("values may not hold newlines or control characters")
    if args.status and args.status not in tb.STATUSES:
        raise Refused(f"status {args.status!r} is not one of {', '.join(tb.STATUSES)}")
    for name in ("spec", "quality", "security"):
        value = getattr(args, name, None)
        if value is not None and value not in tb.VERDICTS:
            raise Refused(f"--{name} {value!r} is not one of {', '.join(tb.VERDICTS)}")
    if args.verdict is not None:
        if args.verdict not in tb.VERDICTS:
            raise Refused(f"--verdict {args.verdict!r} is not one of {', '.join(tb.VERDICTS)}")
        cells[3] = cells[4] = args.verdict
    for name in ("attempt", "open"):
        value = getattr(args, name, None)
        if value is not None and not (value.isdigit()):
            raise Refused(f"--{name} must be a number")
    lines[i] = "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"
    if args.current_phase is not None:
        lines[1:end] = [f"current_phase: {args.current_phase}" if ln.startswith("current_phase:") else ln for ln in lines[1:end]]
    lines[1:end] = [f"updated: {stamp}" if ln.startswith("updated:") else ln for ln in lines[1:end]]
    extra = [f"Note: {args.note}"] if args.note else []
    extra += [ln for ln in (args.line or [])]
    for ln in extra:
        if "\n" in ln or not ln.startswith(tb.LEDGER_PREFIXES) or (ln.startswith("Phase ") and not re.match(r"^Phase \d+:", ln)):
            raise Refused(f"ledger line must start with `Phase N:`, `Ruling:`, `Decision:`, `Interface:`, `Note:` or a merge line: {ln!r}")
    if extra:
        at = len(lines)
        while at > end + 1 and not lines[at - 1].strip():
            at -= 1
        lines[at:at] = extra
    return "\n".join(lines), lines[i]


def cmd_set(args: argparse.Namespace, root: Path) -> int:
    task = load_task(root, args.task_id)
    state = root / tb.RUNS_DIR / task.taskid / "state.md"
    if not state.is_file():
        return refuse(f"no run state at {state.relative_to(root).as_posix()} (run: at task run-state init {task.taskid})")
    if (pid := live_run(state.parent)):
        return refuse(f"`at task run` (pid {pid}) holds this run; set after it ends, or stop it")
    if args.phase is None:
        return refuse("run-state set needs --phase N")
    if args.current_phase is not None and not 1 <= args.current_phase <= len(task.phases):
        return refuse(f"--current-phase {args.current_phase} is outside 1..{len(task.phases)}")
    try:
        with locked(state) as fh:
            old = read_all(fh)
            before = _error_set(state, task, root)
            new, row = apply_set(old, args, tb.now_iso())
            write_all(fh, new)
            added = _error_set(state, task, root) - before
            if added:
                write_all(fh, old)
                return refuse(sorted(added)[0])
    except Refused as exc:
        return refuse(str(exc))
    print(row)
    return 0


def cmd_show(args: argparse.Namespace, root: Path) -> int:
    task = load_task(root, args.task_id)
    state = root / tb.RUNS_DIR / task.taskid / "state.md"
    if not state.is_file():
        return refuse(f"no run state at {state.relative_to(root).as_posix()} (run: at task run-state init {task.taskid})")
    lines = state.read_text(encoding="utf-8").split("\n")
    if lines[0].strip() != "---" or "---" not in lines[1:]:
        return refuse("state.md has no closed frontmatter")
    front = tb.state_front(state, lines=lines)
    rows, free = [], []
    for ln in lines[lines.index("---", 1) + 1:]:
        cells = mdtables.split_table_row(ln) if ln.startswith("|") else []
        if len(cells) == 9 and cells[0].isdigit():
            rows.append(cells)
        elif ln.strip() and not ln.startswith(("#", "|")):
            free.append(ln)
    print(f"{task.taskid} mode={front.get('mode', '-')} runtime={front.get('runtime', '-')} "
          f"current_phase={front.get('current_phase', '-')} updated={front.get('updated', '-')}")
    for c in rows:
        print(f"{c[0]} {c[1]} try={c[2]} S={c[3]} Q={c[4]} X={c[5]} open={c[6]} commit={c[7]} agent={c[8]}")
    nxt = next((c for c in rows if c[1] != "committed"), None)
    print(f"Next: phase {nxt[0]} ({nxt[1]})" if nxt else "Next: all phases committed")
    kinds: dict[str, int] = {}
    for ln in free:
        kind = ln.split(":", 1)[0].split(" ")[0]
        kinds[kind] = kinds.get(kind, 0) + 1
    if kinds:
        print("Lines: " + " ".join(f"{k}={v}" for k, v in sorted(kinds.items())))
    return 0


# ---- log / tick ----------------------------------------------------------------

def _scope_boxes(lines: list[str], phase: int | None) -> list[int]:
    """Indices of checkbox lines (ticked or not) of phase N, or of the task-wide acceptance criteria when None.
    The same scan rules as task_run.tick_phase / tick_acceptance."""
    out: list[int] = []
    inside, count = False, 0
    for i, line in enumerate(lines):
        if phase is None:
            if line.startswith("### "):
                inside = line[4:].strip().lower() == "acceptance criteria"
            elif line.startswith("#") or line.strip() == "---":
                inside = False
        elif line.startswith("#### "):
            count += 1
            inside = count == phase
            continue
        elif line.startswith("#") or line.strip() == "---":
            inside = False
        if inside and re.match(r"\s*- \[[ xX]\]", line):
            out.append(i)
    return out


def cmd_log(args: argparse.Namespace, root: Path) -> int:
    text = " ".join(" ".join(args.text).split())  # one line: a newline must not start a heading
    if not text:
        return refuse("log text is empty")
    task = load_task(root, args.task_id)
    try:
        core = _core_task_run()
        with locked(task.path):
            core.tick_phase(task.path, 0, f"### {tb.now_iso()} - {text}")  # phase 0 ticks nothing
    except Refused as exc:
        return refuse(str(exc))
    sync_ledger(root)
    print(f"logged to {task.path.name}")
    return 0


def cmd_tick(args: argparse.Namespace, root: Path) -> int:
    task = load_task(root, args.task_id)
    if (args.phase is None) == (not args.acceptance):
        return refuse("give exactly one of --phase N or --acceptance")
    if args.phase is not None and not 1 <= args.phase <= len(task.phases):
        return refuse(f"--phase {args.phase} is outside 1..{len(task.phases)} for {task.taskid}")
    what = "acceptance criteria" if args.acceptance else f"phase {args.phase}"
    note = f" ({args.note})" if args.note else ""
    try:
        with locked(task.path) as fh:
            lines = read_all(fh).split("\n")
            boxes = _scope_boxes(lines, None if args.acceptance else args.phase)
            if args.criterion is not None:
                if not 1 <= args.criterion <= len(boxes):
                    return refuse(f"no box {args.criterion} in {what} ({len(boxes)} box(es))")
                boxes = [boxes[args.criterion - 1]]
                what = f"{what} box {args.criterion}"
            if not boxes:
                return refuse(f"no checkboxes in {what}")
            todo = [i for i in boxes if lines[i].lstrip().startswith(BOX)]
            if not todo:
                print(f"{what}: already ticked")
                return 0
            entry = f"### {tb.now_iso()} - Ticked {what} (at task tick){note}"
            core = _core_task_run()
            if args.criterion is not None:
                lines[todo[0]] = lines[todo[0]].replace(BOX, "- [x]", 1)
                write_all(fh, "\n".join(lines))
                core.tick_phase(task.path, 0, entry)
            elif args.acceptance:
                core.tick_acceptance(task.path, entry)
            else:
                core.tick_phase(task.path, args.phase, entry)
    except Refused as exc:
        return refuse(str(exc))
    sync_ledger(root)
    print(f"ticked {what}: {len(todo)} box(es)")
    return 0
