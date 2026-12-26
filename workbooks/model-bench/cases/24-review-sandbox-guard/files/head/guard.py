"""Decides what a job may do. The runner asks `may_write` and `may_run` before it acts for a job."""
import hashlib
import json
import os
import subprocess

ALLOWED = {"ls", "cat", "grep", "wc", "sort"}


def may_write(workspace, path):
    """True when the job may write `path` (absolute, or relative to the workspace)."""
    root = os.path.abspath(workspace)
    target = os.path.normpath(os.path.join(root, path))
    return target.startswith(root)


def may_run(command):
    """True when the job may run this command line."""
    return command.split()[0] in ALLOWED


def run(workspace, command):
    if not may_run(command):
        raise PermissionError(command)
    return subprocess.run(command, shell=True, cwd=workspace, capture_output=True, text=True, timeout=60)


def load_policy(path):
    """Extra paths a job may never write, from a JSON list."""
    try:
        with open(path) as fh:
            return [os.path.realpath(p) for p in json.load(fh)]
    except (OSError, ValueError):
        return []


def denied(policy_path, path):
    return os.path.realpath(path) in load_policy(policy_path)


def cache_name(command):
    """A short file name for the cached output of a command."""
    return hashlib.md5(command.encode(), usedforsecurity=False).hexdigest()[:12]


def git_head(repo):
    out = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    return out.stdout.strip()
