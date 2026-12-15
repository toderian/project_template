"""`at worktrees [prune [--yes]]`: the linked worktrees of this repository, and the removal of the finished ones.

A worktree is finished when its branch is merged into the default branch (its tip is an ancestor of
`origin/HEAD`, else of the local default branch), or when its branch's upstream is gone (the pull request was
merged and its branch deleted; `git fetch --prune` first). `prune` lists what it would remove; `prune --yes`
removes it. Never removed: the main worktree, the one this command runs in, a locked one, one with changed or
untracked files, a detached one. A merged branch is deleted with `git branch -d`; a branch whose upstream is
gone is kept, because a squash merge leaves its commits unmerged. Exit 0, or 2 outside a repository. stdlib only.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

USAGE = "usage: at worktrees [prune [--yes]]"


def _git(cwd, *args) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return p.returncode, p.stdout.strip()


def default_ref(repo) -> str | None:
    rc, out = _git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if rc == 0 and out:
        return out
    for name in ("main", "master"):
        if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}")[0] == 0:
            return f"refs/heads/{name}"
    return None


def entries(repo) -> list[dict]:
    """One dict per worktree of `git worktree list --porcelain`: path, branch (short, or ''), locked; the first is main."""
    rc, out = _git(repo, "worktree", "list", "--porcelain")
    found, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line:
            if cur:
                found.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur = {"path": line[9:], "branch": "", "locked": False}
        elif line.startswith("branch refs/heads/"):
            cur["branch"] = line[18:]
        elif line.startswith("locked"):
            cur["locked"] = True
    for i, e in enumerate(found):
        e["main"] = i == 0
    return found


def state(repo, e: dict, base: str | None, here: Path) -> tuple[str, str]:
    """(`remove` or `keep`, the reason)."""
    path = Path(e["path"])
    if e["main"]:
        return "keep", "main worktree"
    if path.resolve() == here.resolve():
        return "keep", "this worktree"
    if e["locked"]:
        return "keep", "locked"
    if not path.is_dir():
        return "keep", "directory is missing (`git worktree prune` clears the record)"
    if not e["branch"]:
        return "keep", "detached HEAD"
    rc, dirty = _git(path, "status", "--porcelain")
    if rc != 0 or dirty:
        return "keep", "changed or untracked files"
    branch = f"refs/heads/{e['branch']}"
    if base and base != branch and _git(repo, "merge-base", "--is-ancestor", branch, base)[0] == 0:
        return "remove", f"merged into {base.split('/', 2)[-1]}"
    rc, track = _git(repo, "for-each-ref", "--format=%(upstream:track)", branch)
    if "[gone]" in track:
        return "remove", "upstream branch is gone"
    return "keep", "not merged"


def main(argv: list[str], cwd) -> int:
    prune = bool(argv) and argv[0] == "prune"
    rest = argv[1:] if prune else argv
    if any(a not in ("--yes",) for a in rest) or (rest and not prune):
        print(USAGE, file=sys.stderr)
        return 2
    rc, top = _git(cwd, "rev-parse", "--show-toplevel")
    if rc != 0:
        print("at worktrees: not inside a git repository", file=sys.stderr)
        return 2
    here = Path(top)
    if prune:
        _git(here, "fetch", "--prune", "--quiet")
    base = default_ref(here)
    removed = kept = 0
    for e in entries(here):
        verdict, why = state(here, e, base, here)
        name = e["branch"] or "(detached)"
        if verdict == "keep" or not prune:
            print(f"{'finished' if verdict == 'remove' else 'keep':8}  {e['path']}  {name}: {why}")
            kept += 1
            continue
        if "--yes" not in rest:
            print(f"would remove  {e['path']}  {name}: {why}")
            removed += 1
            continue
        if _git(here, "worktree", "remove", e["path"])[0] != 0:
            print(f"keep      {e['path']}  {name}: git worktree remove refused")
            kept += 1
            continue
        removed += 1
        gone = why.startswith("merged") and _git(here, "branch", "-d", e["branch"])[0] == 0
        print(f"removed   {e['path']}  {name}: {why}" + ("; branch deleted" if gone else "; branch kept"))
    if prune:
        print(f"{removed} {'removed' if '--yes' in rest else 'to remove (run `at worktrees prune --yes`)'}, {kept} kept")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Path.cwd()))
