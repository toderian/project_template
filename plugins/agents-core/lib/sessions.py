"""`at sessions [--notice]`: the live Claude Code sessions of this repository and its worktrees.

Sources: Claude Code's own session records (`<config dir>/sessions/<pid>.json`), the run-guard markers (which run a
session has armed) and the leases a session holds. The records are internal to Claude Code and may change with any
version: a record this file cannot read is counted, a missing folder prints `unknown`, and the exit code stays 0.
The `.key` files next to the records are never opened. A record counts as live when its process runs and, where
/proc exists, started when the record says it did (a reused pid does not count).
Same repository: the session's working directory resolves to the same git common directory. A session that works on
this repository from a directory outside it is not found; neither are Codex sessions and sessions on other hosts.
Names are written by other sessions: they are labels, printed quoted and without control characters, and `--notice`
leaves them out. `--notice` (hooks/session-drift.sh) prints one line when another session that is not headless is live.
Exit 0, or 2 on a usage error or outside a repository. stdlib only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

USAGE = "usage: at sessions [--notice]"
MAX_BYTES = 256 * 1024
MAX_PID = 2**31 - 1


def label(value, limit: int = 60) -> str:
    text = "".join(c if c.isprintable() and c not in '"`' else " " for c in str(value or ""))
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def common_dir(cwd) -> Path | None:
    """The git common directory of `cwd` without starting git: the main checkout and its worktrees share it."""
    try:
        here = Path(cwd).resolve()
        for d in (here, *here.parents):
            dot = d / ".git"
            if dot.is_dir():
                return dot.resolve()
            if dot.is_file():
                text = dot.read_text(errors="replace").strip()
                if not text.startswith("gitdir:"):
                    return None
                gitdir = (d / text[7:].strip()).resolve()
                shared = gitdir / "commondir"
                return (gitdir / shared.read_text().strip()).resolve() if shared.is_file() else gitdir
    except (OSError, ValueError):
        pass
    return None


def branch(cwd) -> str:
    import worktrees  # lib/worktrees.py, next to this file
    rc, out = worktrees._git(cwd, "symbolic-ref", "--quiet", "--short", "HEAD")
    return out if rc == 0 else ""


def live(rec: dict) -> bool:
    import lease  # lib/lease.py, next to this file
    start = str(rec.get("procStart") or "")
    return lease.alive({"pid": rec["pid"], "pid_start": int(start) if start.isdecimal() else None})


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def records() -> tuple[list[dict] | None, int]:
    """(the readable records, how many were not readable); None when the folder is missing."""
    try:
        files = sorted(p for p in (config_dir() / "sessions").iterdir() if p.suffix == ".json")
    except OSError:
        return None, 0
    found, bad = [], 0
    for path in files:
        try:
            if not path.is_file() or path.stat().st_size > MAX_BYTES:
                raise ValueError
            rec = json.loads(path.read_text(errors="replace"))
            if not (isinstance(rec, dict) and type(rec.get("pid")) is int and 1 < rec["pid"] <= MAX_PID
                    and isinstance(rec.get("cwd"), str) and isinstance(rec.get("sessionId"), str)):
                raise ValueError
        except FileNotFoundError:  # the session ended between the listing and the read
            continue
        except (OSError, ValueError, RecursionError):
            bad += 1
            continue
        found.append(rec)
    return found, bad


def armed(guard_dir: Path, session: str) -> list[str]:
    """The task ids or run names an unfinished run-guard marker of this session names."""
    marker = guard_dir / Path(session).name
    try:
        text = marker.read_text(errors="replace")
        status = marker.with_name(marker.name + ".status")
        if status.is_file() and "kind=DONE" in status.read_text(errors="replace").splitlines():
            return []
    except OSError:
        return []
    names = []
    for line in text.splitlines():
        cells = line.split("\t")
        if cells[0] == "task" and len(cells) == 3:
            names.append(label(cells[2]))
        elif cells[0] == "state" and len(cells) == 2:
            names.append(label(Path(cells[1]).parent.name))
    return names


def held(session: str) -> list[str]:
    import lease
    names = []
    for path in sorted(lease.lease_dir().glob("*.json")) if lease.lease_dir().is_dir() else []:
        try:
            rec = json.loads(path.read_text(errors="replace"))
            if rec.get("session") == session and lease.state_of(rec) in ("held", "overdue"):
                names.append(label(path.stem))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return names


def headless(rec: dict) -> bool:
    return str(rec.get("entrypoint") or "").startswith("sdk")


def here_sessions(cwd) -> tuple[list[dict] | None, int]:
    repo, (recs, bad) = common_dir(cwd), records()
    if recs is None:
        return None, bad
    return [r for r in recs if common_dir(r["cwd"]) == repo and live(r)], bad


def notice(cwd, me: str) -> int:
    # without this session's id it would report itself
    if not me or common_dir(cwd) is None or os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        return 0
    others = [r for r in here_sessions(cwd)[0] or [] if r["sessionId"] != me and not headless(r)]
    if not others:
        return 0
    count = "1 other session is" if len(others) == 1 else f"{len(others)} other sessions are"
    print(f"{count} live in this repository. Before you change files or use a live service, run "
          "`at sessions`; on an overlap follow agents-core:subagent-protocol references/other-sessions.md.")
    return 0


def main(argv: list[str], cwd, guard_dir: Path) -> int:
    if argv not in ([], ["--notice"]):
        print(USAGE, file=sys.stderr)
        return 2
    me = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if argv:
        return notice(cwd, me)
    if common_dir(cwd) is None:
        print("at sessions: not inside a git repository", file=sys.stderr)
        return 2
    found, bad = here_sessions(cwd)
    if found is None:
        print("sessions: unknown (no Claude Code session records on this machine)")
        return 0
    for r in sorted(found, key=lambda r: r["sessionId"] != me):
        run, leases = armed(guard_dir, r["sessionId"]), held(r["sessionId"])
        print("  ".join([
            f"{label(r.get('status'), 12) or 'unknown':8}", f'"{label(r.get("name")) or "(no name)"}"',
            f"{label(r['cwd'], 200)} ({label(branch(r['cwd'])) or 'no branch'})", f"id {label(r['sessionId'][:8])}",
            *(["run: " + ", ".join(run)] if run else []), *(["holds: " + ", ".join(leases)] if leases else []),
            *(["headless"] if headless(r) else []), *(["(this session)"] if r["sessionId"] == me else [])]))
    if bad:
        print(f"unknown: {bad} session record(s) could not be read, so another session may be missing here")
    elif not any(r["sessionId"] != me for r in found):
        print("no other live session in this repository")
    return 0
