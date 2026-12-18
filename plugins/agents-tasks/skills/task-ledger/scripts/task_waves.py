#!/usr/bin/env python3
"""Start waves of a task's phases or a parent's children, from `After:`/`Files:` or `Blocked by` (stdlib only).

The rule (todo-convention.md §"Planning parallel work"): only a data dependency (a phase needs another's output to
begin) delays a start. Shared files or an unmerged interface order the merge, not the start. So a wave is every unit
whose dependencies are all in earlier waves; units of one wave whose `Files:` overlap start together and merge in
number order, which `merge_order` records.

  at task waves <TASK-ID>     print the waves, the merge order, phases without an `After:` line, and the
                              `Execution:` line the task should carry. Exit 0, 1 when the task is missing.
  at task waves <TASK-ID> [--done P1,P2] [--running P3] [--parked P4]
                              lane refill (any flag, any order, `--done=P1` form; `""`/`none` = empty): print
                              `ready: P5, P6` (units not done, running or parked whose dependencies are all done; a
                              parked unit's dependants stay blocked) or `ready: none`. Units are `P<n>`/`<n>` for
                              phases, task ids for children (archived children count as done). Exit 2 on an unknown
                              unit, 1 on a missing dependency or a cycle.

Used by `sync_todo_ledgers.py` (`at ledger check` warns on a multi-phase task or a multi-child parent without an
`Execution:` line, a phase without `After:`, or an `Execution: parallel (waves: …)` line the waves disagree with).
"""
from __future__ import annotations

import re

AFTER_RE = re.compile(r"^\s*After:\s*(.+?)\s*$", re.M)
FILES_RE = re.compile(r"^\s*Files:\s*(.+?)\s*$", re.M)
EXECUTION_RE = re.compile(r"^Execution:\s*(parallel|sequential)\b(.*)$", re.M | re.I)
PARENT_RE = re.compile(r"^\|\s*Parent\s*\|\s*([^|]*?)\s*\|", re.M)
BLOCKED_RE = re.compile(r"^\|\s*Blocked by\s*\|\s*([^|]*?)\s*\|", re.M)
ID_RE = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")


def phases(text: str) -> list[str]:
    """The body of each `#### ` heading (the ledger's phase count), up to the next heading of any level."""
    out: list[str] | None = None
    bodies: list[list[str]] = []
    for line in text.split("\n"):
        if line.startswith("#### "):
            bodies.append([])
            out = bodies[-1]
        elif line.startswith(("### ", "## ", "# ")) or line.strip() == "---":
            out = None
        elif out is not None:
            out.append(line)
    return ["\n".join(b) for b in bodies]


def after(body: str) -> list[int] | None:
    """The phases an `After:` line names (`none` → []); None when the phase has no `After:` line."""
    m = AFTER_RE.search(body)
    return list(dict.fromkeys(int(x) for x in re.findall(r"\d+", m.group(1)))) if m else None


def fence(body: str) -> list[str]:
    return [x.strip().strip("`").rstrip("/") for m in FILES_RE.findall(body) for x in m.split(",") if x.strip()]


def overlap(a: list[str], b: list[str]) -> list[str]:
    """Entries of `a` that equal, contain or sit inside an entry of `b`."""
    return [x for x in a for y in b if x == y or x.startswith(y + "/") or y.startswith(x + "/")]


def levels(deps: dict) -> list[list] | None:
    """Kahn levels: each unit in the first level after all its dependencies. None on a cycle or an unknown dependency."""
    left, done, out = dict(deps), set(), []
    if any(d not in deps for ds in deps.values() for d in ds):
        return None
    while left:
        ready = [u for u, ds in left.items() if set(ds) <= done]
        if not ready:
            return None
        out.append(ready)
        done |= set(ready)
        for u in ready:
            del left[u]
    return out


def phase_waves(text: str) -> dict:
    """{'waves': [[1, 2], [3]] or None on a bad graph, 'merge': [(1, 2, 'src/a.py')], 'missing_after': [3],
    'could_start_now': [3] (missing `After:` but disjoint from every earlier phase), 'fences': {n: [...]}}."""
    bodies = phases(text)
    fences = {n: fence(b) for n, b in enumerate(bodies, 1)}
    named = {n: after(b) for n, b in enumerate(bodies, 1)}
    deps = {n: (a if a is not None else ([n - 1] if n > 1 else [])) for n, a in named.items()}
    waves = levels(deps)
    merge = []
    for wave in waves or []:
        for i, a in enumerate(wave):
            for b in wave[i + 1:]:
                if shared := overlap(fences[a], fences[b]):
                    merge.append((a, b, shared[0]))
    missing = [n for n, a in named.items() if a is None and len(bodies) > 1]
    free = [n for n in missing if n > 1 and fences[n] and all(fences[m] and not overlap(fences[n], fences[m]) for m in range(1, n))]
    return {"waves": waves, "merge": merge, "missing_after": missing, "could_start_now": free, "fences": fences, "deps": deps}


def ready_units(deps: dict, done: set, running: set, parked: set = frozenset()) -> list:
    """Units not done, running or parked whose dependencies are all done, in the order `deps` lists them."""
    return [u for u, ds in deps.items() if u not in done | running | parked and set(ds) <= done]


def execution_line(waves: list[list], prefix: str = "P") -> str:
    """`Execution: parallel (waves: 1: P1, P2; 2: P3)`, or `Execution: sequential — <reason>` when no wave has two."""
    if not waves or all(len(w) < 2 for w in waves):
        return "Execution: sequential — <reason>"
    return "Execution: parallel (waves: " + "; ".join(f"{k}: " + ", ".join(f"{prefix}{u}" if prefix else str(u) for u in w)
                                                    for k, w in enumerate(waves, 1)) + ")"


def declared(text: str) -> tuple[str, str] | None:
    """('parallel'|'sequential', rest of the line) of the task's `Execution:` line, outside the execution log."""
    m = EXECUTION_RE.search(text.split("\n## Execution log", 1)[0])
    return (m.group(1).lower(), m.group(2).strip()) if m else None


def declared_waves(rest: str) -> list[list[str]] | None:
    """The waves of `(waves: 1: P1, P2; 2: P3)` as [['P1', 'P2'], ['P3']]; None when the line names none."""
    m = re.search(r"\(waves:\s*(.+?)\)", rest)
    if not m:
        return None
    return [[u.strip() for u in part.split(":", 1)[-1].split(",") if u.strip()] for part in m.group(1).split(";")]


def child_waves(children: dict[str, list[str]]) -> list[list[str]] | None:
    """Waves of sibling tasks: `Blocked by` ids outside the siblings are ignored (the parent's order covers them)."""
    return levels({c: [b for b in bs if b in children] for c, bs in children.items()})


def problems(text: str, children: dict[str, list[str]] | None = None) -> list[str]:
    """Warnings for one active task: no `Execution:` line on a multi-phase task or a multi-child parent, a phase
    without `After:`, or a declared wave list that disagrees with the computed one."""
    out = []
    info = phase_waves(text)
    multi = len(info["fences"]) > 1
    kids = children or {}
    if not multi and len(kids) < 2:
        return out
    dec = declared(text)
    if multi and info["missing_after"]:
        out.append("phase(s) " + ", ".join(map(str, info["missing_after"])) + " have no `After:` line (write `After: none` or the prerequisites)")
    if multi and info["waves"] is None:
        out.append("`After:` lines name a missing phase or form a cycle")
    want = info["waves"] if multi else child_waves(kids)
    if dec is None:
        line = execution_line(want, "P" if multi else "") if want else "Execution: sequential — <reason>"
        out.append(f"no `Execution:` line under `### Phases` (computed: {line})")
    elif dec[0] == "parallel" and want is not None and (got := declared_waves(dec[1])) is not None:
        norm = [[u.lstrip("P") if multi else u for u in w] for w in got]
        if norm != [[str(u) for u in w] for w in want]:
            out.append(f"`Execution:` waves differ from `After:`/`Blocked by` (computed: {execution_line(want, 'P' if multi else '')})")
    return out


def main(argv: list[str], root) -> int:
    """`at task waves <TASK-ID>`."""
    import sys
    from pathlib import Path
    from sync_todo_ledgers import Generator
    import argparse
    parser = argparse.ArgumentParser(prog="at task waves", add_help=False)
    parser.add_argument("task_id")
    for flag in ("--done", "--running", "--parked"):
        parser.add_argument(flag)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        print("usage: at task waves <TASK-ID> [--done U,U] [--running U,U] [--parked U,U]", file=sys.stderr)
        return 2
    refill = any(v is not None for v in (args.done, args.running, args.parked))
    gen = Generator(Path(root), check_mode=False)
    path = gen.find_task_path(args.task_id)
    if path is None:
        print(f"no task file found for '{args.task_id}' under docs/tasks_manager/_todos", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    kids = children_of(Path(root), args.task_id)
    arch = Path(root) / "docs/tasks_manager/_todos_archived"
    cancelled = {c for c in children_of(Path(root), args.task_id, "_todos_archived")
                 if any(re.search(rf"^\|\s*Task ID\s*\|\s*{re.escape(c)}\s*\|", t, re.M)
                        and re.search(r"^\|\s*Status\s*\|\s*cancel", t, re.M | re.I)
                        for t in (q.read_text(encoding="utf-8") for q in arch.glob("*.md")))}
    archived = set(children_of(Path(root), args.task_id, "_todos_archived")) - cancelled  # completed children count as done
    info = phase_waves(text)
    if refill:
        phased = len(info["fences"]) > 1
        deps = info["deps"] if phased else {c: [b for b in bs if b in kids or b in archived] for c, bs in kids.items()}
        known = set(deps) | (set() if phased else archived)
        if levels(deps if phased else {**deps, **dict.fromkeys(archived - set(deps), [])}) is None:
            print("After: lines name a missing phase or form a cycle" if phased else "children: `Blocked by` rows form a cycle",
                  file=sys.stderr)
            return 1
        def units(raw):
            if raw is None or raw.strip().lower() in ("", "none"):
                return set()
            return {int(u.lstrip("Pp")) if phased else u for u in re.split(r"[,\s]+", raw) if u}
        try:
            done, running, parked = units(args.done), units(args.running), units(args.parked)
        except ValueError:
            done = running = parked = {None}
        if not (done | running | parked) <= known:
            print(f"unknown unit in --done/--running/--parked (units: {', '.join(map(str, known))})", file=sys.stderr)
            return 2
        stuck = sorted(f"{c} (blocked by cancelled {b})" for c, bs in kids.items() for b in bs if b in cancelled)
        if not phased and stuck:
            print("a child waits on a cancelled task; re-plan its `Blocked by` row: " + ", ".join(stuck), file=sys.stderr)
            return 1
        ready = ready_units(deps, done | archived, running, parked)
        print("ready: " + (", ".join(f"P{u}" if phased else u for u in ready) or "none"))
        return 0
    if len(info["fences"]) > 1:
        waves = info["waves"]
        if waves is None:
            print("After: lines name a missing phase or form a cycle")
            return 1
        for k, w in enumerate(waves, 1):
            print(f"wave {k}: " + ", ".join(f"P{n}" for n in w))
        for a, b, f in info["merge"]:
            print(f"merge order: P{a} before P{b} (both write {f}; they start together)")
        for n in info["missing_after"]:
            hint = "disjoint from every earlier phase: `After: none` starts it in wave 1" if n in info["could_start_now"] else "add its prerequisites"
            print(f"missing After: P{n} ({hint})")
        print(execution_line(waves))
    if len(kids) > 1:
        waves = child_waves(kids)
        for k, w in enumerate(waves or [], 1):
            print(f"children wave {k}: " + ", ".join(w))
        print(execution_line(waves, "") if waves else "children: `Blocked by` rows form a cycle")
    if len(info["fences"]) <= 1 and len(kids) <= 1:
        print("one unit: nothing to run in parallel")
    return 0


def children_of(root, parent: str, folder: str = "_todos") -> dict[str, list[str]]:
    """{child id: its `Blocked by` ids} of the tasks in `folder` (`_todos` open, `_todos_archived` finished) whose
    `Parent` row names `parent`."""
    from pathlib import Path
    out = {}
    for p in sorted((Path(root) / "docs/tasks_manager" / folder).glob("*.md")):
        text = p.read_text(encoding="utf-8")
        m = PARENT_RE.search(text)
        if m and parent in ID_RE.findall(m.group(1)):
            tid = re.search(r"^\|\s*Task ID\s*\|\s*([^|]*?)\s*\|", text, re.M)
            if tid:
                b = BLOCKED_RE.search(text)
                out[tid.group(1)] = ID_RE.findall(b.group(1)) if b else []
    return out
