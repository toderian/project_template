"""Which required sibling repos a task says nothing about.

A task that names a code repo in `Repos` must account for every other required repo of its area in
`.config/repos.project.md`: name it in `Repos` too, or say in an `Unchanged repos` row what was read there
(`<slug>: <evidence with a path>; <slug>: ...`). Without that, a backend task can finish and leave the UI behind.

`at run-guard arm` prints the gaps at the start of a run; `at task run-state check --final` fails on them.
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess


def _rows(text: str):
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            yield [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def _registry(root: Path) -> dict[str, dict[str, str]]:
    path = root / ".config" / "repos.project.md"
    header, out = None, {}
    for cells in _rows(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else ():
        if cells[:2] == ["Repo", "Required"]:
            header = cells
        elif header and len(cells) == len(header) and not set(cells[0]) <= set("-: "):
            out[cells[0]] = dict(zip(header, cells))
    return out


def _common_dir(path: Path) -> Path | None:
    """The shared git directory: equal for a checkout and all its worktrees."""
    try:
        p = subprocess.run(["git", "-C", str(path), "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (path / p.stdout.strip()).resolve() if p.returncode == 0 else None


def _hub_slug(root: Path) -> str | None:
    path = root / ".local" / "repos.map"
    own = _common_dir(root)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() and own else ():
        slug, sep, where = line.partition(":")
        if sep and not line.lstrip().startswith("#") and where.strip() and _common_dir(Path(where.strip())) == own:
            return slug.strip()
    return None


def gaps(root: Path, task_text: str) -> list[str]:
    """The slugs the task must still account for. Empty when the registry, the map or the hub's own row is unknown."""
    registry = _registry(root)
    hub = _hub_slug(root) if registry else None
    meta: dict[str, str] = {}
    for cells in _rows(task_text.split("\n## ", 1)[0]):
        if len(cells) == 2:
            meta.setdefault(cells[0].lower(), cells[1])
    named = {s.strip() for s in meta.get("repos", "").split(",")} & set(registry)
    if hub is None or not named - {hub}:
        return []
    unchanged = {}
    for part in meta.get("unchanged repos", "").split(";"):
        slug, _, why = part.partition(":")
        unchanged[slug.strip()] = why.strip()
    area = meta.get("area", "")
    return [slug for slug, row in registry.items()
            if slug not in named | {hub} and row.get("Required") == "yes" and row.get("Work mode") != "read-only"
            and area in [a.strip() for a in row.get("Areas", "").split(",")]
            and "/" not in unchanged.get(slug, "")]


def message(taskid: str, slugs: list[str]) -> str:
    return (f"{taskid} says nothing about {', '.join(slugs)} (required, same area). Read what a user of this change sees "
            "there (error codes and texts, labels, forms, API calls), then add the repo to `Repos` with a phase for "
            "its part, or add the row `| Unchanged repos | <slug>: <what was read, with a path> |`")
