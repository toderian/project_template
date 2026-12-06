#!/usr/bin/env python3
"""The owner's git rules: what an agent may push and merge, per repo and branch. Reader only; `at grant rule` writes.

File: <grants store_root()>/git-rules.json, {"<host/owner/name>|*": {"push"|"merge": {"<branch or glob>": "allow|ask|deny"}}}.
check(identity, action, target) -> (verdict, rule). Order: the repo's exact key, its globs in file order, then (a hub-marked
repo only) push allow, then the "*" repo's entry the same way, then DEFAULT. A force push is deny, with no file key. A
missing file reads DEFAULT; a broken file or an unknown value reads deny everywhere. No identity reads the "*" entry only;
`strict` (a push whose destination the hook cannot resolve) reads the strictest of every entry and the default.

CLI: `git_rules.py check <url|identity|-> <action> <target>` prints `<verdict><TAB><rule>`, exit 0. stdlib only, no network.
"""
from __future__ import annotations

import fnmatch
import json
import os
import sys
from pathlib import Path

import grants  # lib/grants.py, next to this file: store_root, hub_marked

VERDICTS = ("allow", "ask", "deny")
ACTIONS = ("push", "merge")
DEFAULT = {"push": {"main": "ask", "master": "ask", "develop": "ask", "*": "allow"}, "merge": {"*": "ask"}}


def path() -> Path:
    return grants.store_root() / "git-rules.json"


def load() -> tuple[dict | None, str]:
    """(rules, "") for a valid file or no file ({}); (None, parse error) for a broken one."""
    f = path()
    try:
        rules = json.loads(f.read_text(encoding="utf-8"))
        ok = isinstance(rules, dict) and all(
            isinstance(r, str) and (r == "*" or grants.repo_identity(r) == r) and isinstance(e, dict) and all(
                a in ACTIONS and isinstance(m, dict) and all(isinstance(b, str) and v in VERDICTS for b, v in m.items())
                for a, m in e.items()) for r, e in rules.items())
        return (rules, "") if ok else (None, f"{f}: not {{repo: {{push|merge: {{branch: allow|ask|deny}}}}}}")
    except FileNotFoundError as e:
        return ({}, "") if not os.path.lexists(f) else (None, f"{f}: {e}")  # a dangling symlink is broken, not missing
    except (OSError, ValueError) as e:
        return None, f"{f}: {e}"


def _match(entry: dict, action: str, target: str) -> tuple[str, str] | None:
    """The verdict and branch key of `entry`: the exact branch, else the first glob in file order."""
    rows = entry.get(action, {}) if isinstance(entry, dict) else {}
    if target in rows:
        return rows[target], target
    return next(((v, k) for k, v in rows.items() if fnmatch.fnmatchcase(target, k)), None)


def check(identity: str | None, action: str, target: str) -> tuple[str, str]:
    """(allow|ask|deny, the rule that decided it, for a message)."""
    if action == "force_push":
        return "deny", "force push is never allowed"
    if not target or target.startswith(("refs/", "+")) or ":" in target:
        return "deny", f"name the branch: {target!r} is not a plain branch name"
    rules, err = load()
    if rules is None:
        return "deny", err
    ident = (identity or "").lower()
    hit = _match(rules.get(ident, {}), action, target) if ident and ident != "*" else None
    if hit:
        return hit[0], f"{ident} {action} {hit[1]}"
    if ident and ident != "*" and action == "push" and grants.hub_marked(ident):
        return "allow", f"{ident} is the hub"
    hit = _match(rules.get("*", {}), action, target)
    if hit:
        return hit[0], f"* {action} {hit[1]}"
    hit = _match(DEFAULT, action, target)
    return (hit[0], f"default {action} {hit[1]}") if hit else ("deny", f"no rule for {action}")


def strict(action: str, target: str) -> tuple[str, str]:
    """The destination is unknown: the strictest verdict of every repo entry, the "*" entry and the default (no hub allow)."""
    rules, err = load()
    if rules is None:
        return "deny", err
    return max((check(i, action, target) for i in (None, *rules)), key=lambda v: VERDICTS.index(v[0]))


def describe(identity: str | None) -> list[str]:
    """The lines `at doctor` prints: the file and, per action, the verdict for the protected branches and `*`."""
    rules, err = load()
    if rules is None:
        return [f"git rules BROKEN, every push and merge reads deny: {err}"]
    out = [f"git rules: {path()} ({'present' if path().exists() else 'absent, defaults apply'})"]
    for action in ACTIONS:
        hub = action == "merge" and identity and grants.hub_marked(identity)
        out.append(f"git rules {identity or '*'} {action}: " + ("hub: outside the merge rule" if hub else ", ".join(
            f"{b}={check(identity, action, b)[0]}" for b in ("main", "master", "develop", "feature"))))
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[0] != "check":
        print("usage: git_rules.py check <identity|-> <action> <target>", file=sys.stderr)
        return 2
    # the repo is a url or `host/owner/name`; "-" or no identity (a path, a url that parses to none) is unresolved: strict
    identity = None if argv[1] == "-" else grants.repo_identity(argv[1])
    verdict, rule = check(identity, argv[2], argv[3]) if identity else strict(argv[2], argv[3])
    print(f"{verdict}\t{rule}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
