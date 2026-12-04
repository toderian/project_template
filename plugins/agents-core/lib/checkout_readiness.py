"""Run an owner-selected, revision-pinned Bash prerequisite in its actual worktree."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path


class NotReady(ValueError):
    pass


def _env() -> dict:
    return {k: v for k, v in os.environ.items()
            if not k.startswith("GIT_") and k not in ("BASH_ENV", "ENV", "AGENTS_SUP_CHAT_TOKEN")}


def _git(checkout: Path, *args: str):
    try:
        return subprocess.run(["git", "-C", str(checkout), *args], env=_env(), capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as e:
        raise NotReady(f"{checkout}: git {args[0]} failed: {e}") from e


def resolve_revision(checkout: Path, ref: str) -> str:
    top = _git(checkout, "rev-parse", "--show-toplevel")
    if top.returncode or Path(os.fsdecode(top.stdout.rstrip(b"\n"))).resolve() != checkout.resolve():
        raise NotReady(f"{checkout}: expected a Git worktree root")
    value = _git(checkout, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    if value.returncode:
        raise NotReady(f"{checkout}: cannot resolve starting revision {ref}")
    return value.stdout.decode("ascii").strip()


def selected_script(checkout: Path) -> str | None:
    setting = _git(checkout, "config", "--local", "--no-includes", "--get", "agents.readinessCheck")
    if setting.returncode == 1:  # no local opt-in
        return None
    path = os.fsdecode(setting.stdout.rstrip(b"\n"))
    if (setting.returncode or not path or path.startswith("/") or re.search(r"[\x00-\x1f\x7f]", path)
            or any(p in ("", ".", "..") for p in path.split("/"))):
        raise NotReady(f"{checkout}: agents.readinessCheck must name a tracked relative Bash script")
    return path


def check(checkout: Path, revision: str = "HEAD", resource: str = "dispatch", *, allow_script: bool = True) -> None:
    """The script receives the stage/resource as $1. Only its committed bytes are executed."""
    checkout = Path(checkout)
    base = resolve_revision(checkout, revision)
    if not os.access(checkout, os.W_OK):
        raise NotReady(f"{checkout}: checkout is not writable")
    path = selected_script(checkout)
    if path is None:
        return
    if not allow_script:
        raise NotReady(f"{checkout}: maintenance providers cannot run the configured agents.readinessCheck script")
    tree = _git(checkout, "--literal-pathspecs", "ls-tree", "-z", "--end-of-options", base, "--", path)
    header = tree.stdout.partition(b"\t")[0].split()
    if tree.returncode or len(header) != 3 or header[0] not in (b"100644", b"100755") or header[1] != b"blob":
        raise NotReady(f"{checkout}: readiness script {path} is missing or not a regular file at {base[:12]}")
    script = _git(checkout, "cat-file", "blob", header[2].decode("ascii"))
    if script.returncode:
        raise NotReady(f"{checkout}: cannot read {path} at {base[:12]}")
    try:
        result = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-s", "--", resource], cwd=checkout,
                                env=_env(), input=script.stdout, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=10)
    except (OSError, subprocess.SubprocessError) as e:
        raise NotReady(f"{checkout}: readiness {path} ({resource}) failed: {e}") from e
    if result.returncode:
        lines = result.stdout.decode("utf-8", "replace").splitlines()
        reason = lines[-1][:240] if lines else f"exit {result.returncode}"
        raise NotReady(f"{checkout}: readiness {path} ({resource}): {reason}")
