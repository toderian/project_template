"""`at check [--base REV] [--skip-commands] [--json]` | `at check --install-hook|--uninstall-hook` — the deterministic gate a code checkout passes before a push.

Two parts, both on the commit that is checked out (HEAD, with no uncommitted change to a tracked file):

1. The commands of `.agents/checks.json` (lint, typecheck, build, tests), in order, stopping at the first that fails.
2. What the branch adds, measured from its merge-base with the base branch to HEAD:
   - `unused-module`     an added Python or TS/JS module that no runtime file imports (tests do not count);
   - `round-named-test`  an added test file named after a review round (codex2, round3, review, lane1);
   - `task-named-test`   an added test file whose name matches `task_id_pattern`, when the list sets one;
   - `large-fixture`     an added fixture file over `limits.fixture_lines` lines (default 1000);
   - `test-ratio`        added test and fixture lines over `limits.test_ratio` times the added runtime lines
                         (default 3), once they pass TEST_MIN lines.

A flag fails the check unless an `accept` entry of the list names it with a reason. On a pass the command writes a
stamp for the commit under <git-common-dir>/agents/checked/; the push hook (block-dangerous-git.sh) asks for that
stamp when the pushed commit carries `.agents/checks.json`.

That hook sees only a push an agent issues. `at check --install-hook` writes a git `pre-push` hook into the checkout,
which asks for the same stamp on every push, the owner's own shell included; `--uninstall-hook` removes it. The hook
is plain sh and needs no plugin at push time. `git push --no-verify` skips it; the push hook still holds an agent.

`.agents/checks.json`:

    {"base": "origin/develop",
     "commands": [{"name": "lint", "run": "ruff check ."}, {"name": "test", "run": "pytest -q", "timeout_minutes": 30}],
     "limits": {"fixture_lines": 1000, "test_ratio": 3},
     "task_id_pattern": "rm[-_]?\\d+",
     "ignore": ["vendor/*"],
     "accept": [{"flag": "unused-module", "path": "pkg/plugins/*.py", "reason": "loaded by name from config"}],
     "ship": [{"step": "merge-base"}, {"step": "bump", "run": "scripts/bump.sh", "timeout_minutes": 5},
              {"step": "check"}, {"step": "push"}, {"step": "pr", "base": "develop", "draft": false}]}

`ship` is what `at pr ready` runs, in order, each step at most once (lib/pr_merge.py): `merge-base` merges the PR base
into the branch; `bump` runs `run` and commits what it changed. It is skipped while such a commit is not pushed; after a
push it runs again, so the command must change nothing when the version is already bumped; `check` runs `at check`; `push` pushes where the git rules allow; `pr` creates the pull request into
`base` (else the run's `Stack:` base branch of this branch, else the remote's default branch) or marks its draft ready
(`draft`: true keeps it a draft). It never merges a pull request. The list is optional; only `at pr ready` reads it.

Import resolution is static and best effort: no dynamic imports, no loading by config name; Python modules match by
dotted-path suffix. A module loaded only that way is flagged; accept it with the reason. Next.js route files,
`*.config.*` files, `__main__.py` and files with an `if __name__ == "__main__"` block count as used.

Exit codes: 0 passed (stamp written), 1 a command failed or a flag has no reason, 2 usage or setup error.
Python 3 stdlib only. Imported by lib/at.py.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import posixpath
import re
import subprocess
import sys
import time
import warnings
from pathlib import Path

CONFIG = ".agents/checks.json"
FLAGS = ("unused-module", "round-named-test", "task-named-test", "large-fixture", "test-ratio")
FIXTURE_LINES, TEST_RATIO, TEST_MIN = 1000, 3, 300
COMMAND_TIMEOUT_MIN = 20
REASON_MIN = 10  # characters: "ok" is not a reason
SHIP_STEPS = {"merge-base": (), "bump": ("run", "timeout_minutes"), "check": (), "push": (), "pr": ("base", "draft")}
JS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
TEST_DIRS = {"tests", "test", "__tests__", "__mocks__", "e2e", "spec", "specs"}
FIXTURE_DIRS = {"fixtures", "fixture", "__fixtures__", "__snapshots__", "testdata", "test_data"}
NEXT_ROUTE_NAMES = {"page", "layout", "route", "loading", "error", "not-found", "template", "default", "global-error",
                    "opengraph-image", "twitter-image", "icon", "apple-icon", "sitemap", "robots", "manifest"}
NEXT_ROOT_FILES = {"middleware", "instrumentation"}
REVIEW_ROUND = re.compile(r"(?:^|[-_.])(codex\d*|round[-_]?\d+|re-?review|review[-_]?\d*|lane[-_]?\d+|fix[-_]?round[-_]?\d*)(?=[-_.]|$)", re.I)
JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(\s*|\brequire\s*\(\s*|\bimport\s+)['"]([^'"]+)['"]""")


class CheckError(ValueError):
    """The checkout, the base or `.agents/checks.json` cannot be used."""


def git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        if check:
            raise CheckError(f"git {' '.join(args[:2])} failed: {proc.stderr.strip() or proc.stdout.strip()}")
        return ""
    return proc.stdout


# ---------- the list ----------

def load_config(repo: Path) -> dict:
    """The validated `.agents/checks.json` of the checkout; {} when there is none."""
    path = repo / CONFIG
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CheckError(f"{CONFIG}: not readable JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise CheckError(f"{CONFIG}: must be a JSON object")
    commands = data.get("commands", [])
    if not isinstance(commands, list):
        raise CheckError(f"{CONFIG}: `commands` must be a list")
    seen = set()
    for i, cmd in enumerate(commands):
        if not (isinstance(cmd, dict) and isinstance(cmd.get("name"), str) and re.fullmatch(r"[A-Za-z0-9._-]+", cmd["name"])
                and isinstance(cmd.get("run"), str) and cmd["run"].strip()):
            raise CheckError(f"{CONFIG}: commands[{i}] needs `name` (letters, digits, . _ -) and `run`")
        if cmd["name"] in seen:
            raise CheckError(f"{CONFIG}: two commands are named {cmd['name']!r}")
        seen.add(cmd["name"])
        t = cmd.get("timeout_minutes", COMMAND_TIMEOUT_MIN)
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0:
            raise CheckError(f"{CONFIG}: commands[{i}].timeout_minutes must be a positive number")
    limits = data.get("limits", {})
    if not isinstance(limits, dict) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 for v in limits.values()):
        raise CheckError(f"{CONFIG}: `limits` must be an object of positive numbers")
    pattern = data.get("task_id_pattern")
    if pattern is not None:
        try:
            re.compile(pattern if isinstance(pattern, str) else None)
        except (re.error, TypeError) as exc:
            raise CheckError(f"{CONFIG}: `task_id_pattern` is not a regular expression ({exc})") from exc
    if not (isinstance(data.get("ignore", []), list) and all(isinstance(g, str) for g in data.get("ignore", []))):
        raise CheckError(f"{CONFIG}: `ignore` must be a list of path globs")
    accept = data.get("accept", [])
    if not isinstance(accept, list):
        raise CheckError(f"{CONFIG}: `accept` must be a list")
    for i, entry in enumerate(accept):
        if not (isinstance(entry, dict) and entry.get("flag") in FLAGS):
            raise CheckError(f"{CONFIG}: accept[{i}].flag must be one of {', '.join(FLAGS)}")
        if not isinstance(entry.get("path", "*"), str):
            raise CheckError(f"{CONFIG}: accept[{i}].path must be a path glob")
        if not (isinstance(entry.get("reason"), str) and len(entry["reason"].strip()) >= REASON_MIN):
            raise CheckError(f"{CONFIG}: accept[{i}] needs a `reason` of at least {REASON_MIN} characters")
    if not isinstance(data.get("base", ""), str):
        raise CheckError(f"{CONFIG}: `base` must be a revision name")
    validate_ship(data.get("ship", []))
    return data


def validate_ship(ship) -> None:
    """The `ship` list; an unknown step or key is refused, so a typo never drops a step's setting silently."""
    if not isinstance(ship, list):
        raise CheckError(f"{CONFIG}: `ship` must be a list")
    seen = set()
    for i, step in enumerate(ship):
        name = step.get("step") if isinstance(step, dict) else None
        if not isinstance(name, str) or name not in SHIP_STEPS or name in seen:
            raise CheckError(f"{CONFIG}: ship[{i}].step is {name!r}: it must be one of {', '.join(SHIP_STEPS)}, each at most once")
        seen.add(name)
        unknown = sorted(set(step) - {"step", *SHIP_STEPS[name]})
        if unknown:
            raise CheckError(f"{CONFIG}: ship[{i}] ({name}) has unknown keys: {', '.join(unknown)}")
        if name == "bump" and not (isinstance(step.get("run"), str) and step["run"].strip()):
            raise CheckError(f"{CONFIG}: ship[{i}] (bump) needs `run`")
        t = step.get("timeout_minutes", COMMAND_TIMEOUT_MIN)
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0:
            raise CheckError(f"{CONFIG}: ship[{i}].timeout_minutes must be a positive number")
        if "base" in step and not (isinstance(step["base"], str) and step["base"]):
            raise CheckError(f"{CONFIG}: ship[{i}].base must be a branch name")
        if not isinstance(step.get("draft", False), bool):
            raise CheckError(f"{CONFIG}: ship[{i}].draft must be true or false")


def resolve_base(repo: Path, named: str | None, config: dict) -> str:
    """The merge-base of HEAD with the base branch: --base, the list's `base`, the remote's default, a protected branch."""
    candidates = [named or config.get("base") or ""]
    if not candidates[0]:
        protected = (git(repo, "config", "--get", "agents.protectedBranches", check=False).strip() or "main master develop").split()
        candidates = ["refs/remotes/origin/HEAD"] + [f"refs/remotes/origin/{b}" for b in protected] + [f"refs/heads/{b}" for b in protected]
    for name in candidates:
        if name.startswith("-"):
            raise CheckError(f"base revision not found: {name}")
        if git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{name}^{{commit}}", check=False).strip():
            base = git(repo, "merge-base", name, "HEAD", check=False).strip()
            if base:
                return base
            if named or config.get("base"):
                raise CheckError(f"HEAD has no common commit with {name}")
    if named or config.get("base"):
        raise CheckError(f"base revision not found: {candidates[0]}")
    raise CheckError("no base branch found (origin/HEAD, main, master, develop); pass --base REV or set `base` in " + CONFIG)


# ---------- what a path is ----------

def is_test(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if set(parts[:-1]) & (TEST_DIRS | FIXTURE_DIRS):
        return True
    return (name.startswith(("test_", "test-")) or name == "conftest.py"
            or re.search(r"[-_.](test|spec)\.[^.]+$", name) is not None or name.endswith(".snap"))


def is_fixture(path: str) -> bool:
    if set(path.split("/")[:-1]) & FIXTURE_DIRS:
        return True
    return is_test(path) and not path.endswith((".py",) + JS_EXTS)  # a data file next to tests


def bucket(path: str) -> str:
    return "fixtures" if is_fixture(path) else "tests" if is_test(path) else "runtime"


def read(repo: Path, path: str) -> str:
    try:
        return (repo / path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ---------- Python ----------

def py_module_name(path: str) -> str:
    parts = path[: -len(".py")].split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def py_imports(path: str, source: str) -> set[str]:
    """Dotted names one file imports, relative ones resolved from the repo root."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    package = path.split("/")[:-1]
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)] if node.level > 1 else package
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            if module:
                names.add(module)
            names.update(f"{module}.{a.name}" if module else a.name for a in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # A string such as an importlib path or a "pkg.mod:attr" entry point.
            if "." in node.value and re.fullmatch(r"[A-Za-z_][\w.]*(:\w+)?", node.value):
                names.add(node.value.split(":")[0])
    return names


def py_used(module: str, is_package: bool, imported: set[str]) -> bool:
    """True when an imported name is the module, matched by dotted-path suffix; a submodule import loads its package."""
    for name in imported:
        candidates = [name]
        if is_package:
            parts = name.split(".")
            candidates += [".".join(parts[:i]) for i in range(len(parts) - 1, 0, -1)]
        if any(module == c or module.endswith("." + c) for c in candidates):
            return True
    return False


# ---------- TS / JS ----------

def alias_roots(repo: Path) -> dict[str, str]:
    """`@/` style path aliases from tsconfig/jsconfig; `@/` is the repo root by default."""
    roots = {"@/": ""}
    for cfg in ("tsconfig.json", "jsconfig.json"):
        try:
            text = re.sub(r"^\s*//.*$", "", (repo / cfg).read_text(encoding="utf-8"), flags=re.M)
            paths = json.loads(text).get("compilerOptions", {}).get("paths", {})
        except (OSError, ValueError, AttributeError):
            continue
        for key, targets in paths.items() if isinstance(paths, dict) else ():
            if key.endswith("/*") and targets and isinstance(targets[0], str):
                target = posixpath.normpath(targets[0].rstrip("*").rstrip("/") or ".")
                roots[key[:-1]] = "" if target == "." else target + "/"
    return roots


def js_resolve(importer: str, spec: str, roots: dict[str, str], files: set[str]) -> str | None:
    if spec.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec))
    else:
        for prefix, root in roots.items():
            if spec.startswith(prefix):
                base = posixpath.normpath(root + spec[len(prefix):])
                break
        else:
            return None
    stem = re.sub(r"\.(js|mjs|cjs|jsx)$", "", base)  # `./x.js` in TS source names x.ts
    candidates = [base] + [b + e for b in (base, stem) for e in JS_EXTS] + [f"{base}/index{e}" for e in JS_EXTS]
    return next((c for c in candidates if c in files), None)


def js_is_framework_entry(path: str) -> bool:
    parts = path.split("/")
    stem = parts[-1].split(".")[0]
    if ".config." in parts[-1]:
        return True
    if parts[0] == "pages" or parts[:2] == ["src", "pages"]:
        return True
    if (parts[0] == "app" or parts[:2] == ["src", "app"]) and stem in NEXT_ROUTE_NAMES:
        return True
    return stem in NEXT_ROOT_FILES and (len(parts) == 1 or parts[:-1] == ["src"])


# ---------- the diff ----------

def unused_modules(repo: Path, added: list[str], files: set[str]) -> list[str]:
    """Added runtime modules no runtime file reaches. A group of new modules that only import each other is unused too."""
    runtime = [f for f in files if bucket(f) == "runtime"]
    importers: dict[str, set[str]] = {}  # added module -> runtime files that import it
    entries: set[str] = set()
    added_py = [p for p in added if p.endswith(".py") and bucket(p) == "runtime" and p in files]
    if added_py:
        imported_by = {f: py_imports(f, read(repo, f)) for f in runtime if f.endswith(".py")}
        for path in added_py:
            source = read(repo, path)
            if path.endswith("__main__.py") or re.search(r"""if\s+__name__\s*==\s*['"]__main__['"]""", source):
                entries.add(path)
            module, package = py_module_name(path), path.endswith("__init__.py")
            importers[path] = {f for f, names in imported_by.items() if f != path and py_used(module, package, names)}
    added_js = [p for p in added if p.endswith(JS_EXTS) and not p.endswith(".d.ts") and bucket(p) == "runtime" and p in files]
    if added_js:
        roots = alias_roots(repo)
        for path in added_js:
            importers[path] = set()
            if js_is_framework_entry(path):
                entries.add(path)
        for f in runtime:
            if f.endswith(JS_EXTS):
                for spec in JS_IMPORT.findall(read(repo, f)):
                    target = js_resolve(f, spec, roots, files)
                    if target in importers and target != f:
                        importers[target].add(f)
    used, changed = set(entries), True
    while changed:  # used = reached from code that existed before the branch, or from an entry point
        changed = False
        for path, sources in importers.items():
            if path not in used and any(s not in importers or s in used for s in sources):
                used.add(path)
                changed = True
    return sorted(p for p in importers if p not in used)


def diff_flags(repo: Path, base: str, config: dict) -> tuple[list[dict], dict[str, int]]:
    """([{flag, path, detail}], added lines per bucket) for base → HEAD, `ignore` globs left out."""
    ignore = config.get("ignore", [])
    keep = lambda p: p and not any(fnmatch.fnmatchcase(p, g) for g in ignore)  # noqa: E731
    added = [p for p in git(repo, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", base, "HEAD").split("\0") if keep(p)]
    files = {p for p in git(repo, "ls-files", "-z").split("\0") if p}
    limits = config.get("limits", {})
    fixture_max, ratio = limits.get("fixture_lines", FIXTURE_LINES), limits.get("test_ratio", TEST_RATIO)
    task_re = re.compile(config["task_id_pattern"], re.I) if config.get("task_id_pattern") else None
    flags = [{"flag": "unused-module", "path": p, "detail": "no runtime file imports it"}
             for p in unused_modules(repo, added, files)]
    for path in added:
        name = path.split("/")[-1]
        if is_test(path) and not is_fixture(path):
            m = REVIEW_ROUND.search(name)
            if m:
                flags.append({"flag": "round-named-test", "path": path, "detail": f"named after a review round ({m.group(1)}): name it after the behaviour it tests"})
            elif task_re and task_re.search(name):
                flags.append({"flag": "task-named-test", "path": path, "detail": "named after a task: name it after the behaviour it tests"})
        if is_fixture(path) and path in files:
            count = read(repo, path).count("\n")
            if count > fixture_max:
                flags.append({"flag": "large-fixture", "path": path, "detail": f"{count} lines, limit {fixture_max:g}"})
    totals = {"runtime": 0, "tests": 0, "fixtures": 0}
    for line in git(repo, "diff", "--numstat", "--no-renames", "-z", base, "HEAD").split("\0"):
        if line.count("\t") < 2:
            continue
        plus, _minus, path = line.split("\t", 2)
        if plus != "-" and keep(path) and not re.search(r"\.(md|mdx|rst|txt|lock)$", path, re.I):
            totals[bucket(path)] += int(plus)
    support = totals["tests"] + totals["fixtures"]
    if support >= TEST_MIN and support > ratio * totals["runtime"]:
        flags.append({"flag": "test-ratio", "path": "", "detail": f"tests + fixtures +{support} lines against runtime +{totals['runtime']} "
                      f"(limit {ratio:g}x): look for tests of code that is not shipped"})
    return flags, totals


def accepted(flag: dict, config: dict) -> str | None:
    """The written reason that accepts this flag, or None."""
    for entry in config.get("accept", []):
        if entry["flag"] == flag["flag"] and fnmatch.fnmatchcase(flag["path"], entry.get("path", "*")):
            return entry["reason"].strip()
    return None


# ---------- commands and the stamp ----------

def common_dir(repo: Path) -> Path:
    return (repo / git(repo, "rev-parse", "--git-common-dir").strip()).resolve()


def run_commands(repo: Path, config: dict, sha: str) -> list[dict]:
    """Run each command in order from the repo root; stop at the first failure. [{name, ok, seconds, log, tail}]."""
    logs = common_dir(repo) / "agents" / "check-logs"
    logs.mkdir(parents=True, exist_ok=True)
    out = []
    for cmd in config.get("commands", []):
        log = logs / f"{sha[:12]}-{cmd['name']}.log"
        started, timed_out = time.monotonic(), False
        with log.open("wb") as fh:
            try:
                rc = subprocess.run(["sh", "-c", cmd["run"]], cwd=repo, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    timeout=cmd.get("timeout_minutes", COMMAND_TIMEOUT_MIN) * 60).returncode
            except subprocess.TimeoutExpired:
                rc, timed_out = 124, True
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
        out.append({"name": cmd["name"], "ok": rc == 0, "exit": rc, "timed_out": timed_out,
                    "seconds": round(time.monotonic() - started), "log": str(log), "tail": [] if rc == 0 else tail})
        if rc != 0:
            break
    return out


def stamp_path(repo: Path, sha: str) -> Path:
    return common_dir(repo) / "agents" / "checked" / sha


def run(repo: Path, base_name: str | None = None, skip_commands: bool = False) -> dict:
    top = git(repo, "rev-parse", "--show-toplevel", check=False).strip()
    if not top:
        raise CheckError(f"{repo} is not a git checkout")
    repo = Path(top)
    sha = git(repo, "rev-parse", "--verify", "HEAD^{commit}", check=False).strip()
    if not sha:
        raise CheckError("this checkout has no commit yet")
    dirty = git(repo, "status", "--porcelain", "--untracked-files=no").strip("\n")
    if dirty:
        raise CheckError("tracked files have uncommitted changes; commit first: the check runs on the commit that is pushed\n"
                         + "\n".join(dirty.splitlines()[:10]))
    config = load_config(repo)
    base = resolve_base(repo, base_name, config)
    flags, totals = diff_flags(repo, base, config)
    for flag in flags:
        flag["accepted"] = accepted(flag, config)
    open_flags = [f for f in flags if not f["accepted"]]
    commands = [] if skip_commands else run_commands(repo, config, sha)
    configured = len(config.get("commands", []))
    commands_ok = all(c["ok"] for c in commands) and (skip_commands or len(commands) == configured)
    passed = not open_flags and commands_ok
    stamped = passed and not (skip_commands and configured)
    result = {"sha": sha, "base": base, "passed": passed, "stamped": stamped, "flags": flags, "added": totals,
              "commands": commands, "skipped_commands": bool(skip_commands and configured), "has_config": bool(config),
              "config_changed": bool(git(repo, "diff", "--name-only", base, "HEAD", "--", CONFIG, check=False).strip())}
    if stamped:
        path = stamp_path(repo, sha)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sha": sha, "base": base, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                    "commands": [c["name"] for c in commands],
                                    "accepted": [{"flag": f["flag"], "path": f["path"], "reason": f["accepted"]} for f in flags if f["accepted"]]},
                                   indent=2) + "\n", encoding="utf-8")
    return result


def render(result: dict) -> list[str]:
    out = [f"at check: {result['sha'][:9]} against base {result['base'][:9]}"]
    a = result["added"]
    out.append(f"added lines: runtime {a['runtime']}, tests {a['tests']}, fixtures {a['fixtures']}")
    if not result["has_config"]:
        out.append(f"note: no {CONFIG} here, so no commands ran and the push hook asks for no stamp")
    if result["config_changed"]:
        out.append(f"note: this branch changes {CONFIG}; a reviewer reads that diff")
    for c in result["commands"]:
        state = "ok" if c["ok"] else "TIMED OUT" if c["timed_out"] else f"FAILED (exit {c['exit']})"
        out.append(f"command {c['name']}: {state}, {c['seconds']} s, log {c['log']}")
        out += [f"    {line}" for line in c["tail"]]
    if result["skipped_commands"]:
        out.append("commands skipped (--skip-commands): no stamp")
    for f in result["flags"]:
        where = f" {f['path']}" if f["path"] else ""
        if f["accepted"]:
            out.append(f"accepted {f['flag']}{where}: {f['accepted']}")
        else:
            out.append(f"FLAG {f['flag']}{where}: {f['detail']}")
    if any(not f["accepted"] for f in result["flags"]):
        out.append(f"each FLAG: delete or wire the code, or add an `accept` entry with a `reason` to {CONFIG} "
                   "(the reviewer and the owner read it)")
    if result["passed"]:
        out.append("PASS" + (": stamp written, the push hook accepts this commit" if result["stamped"] else " (diff part only)"))
    else:
        out.append("FAIL: no stamp")
    return out


# ---------- the git pre-push hook ----------

HOOK_MARK = "# agents-template pre-push check"
HOOK = rf"""#!/bin/sh
{HOOK_MARK} (written by `at check --install-hook`; `at check --uninstall-hook` removes it)
# Refuses a push of a commit that carries {CONFIG} and has no stamp of a passing `at check`.
case "$(git config --get agents.checkRequired 2>/dev/null | tr '[:upper:]' '[:lower:]')" in false|0|no|off) exit 0 ;; esac
common=$(git rev-parse --git-common-dir 2>/dev/null) || exit 0
while read -r _ref sha _rest; do
  case "$sha" in *[!0]*) ;; *) continue ;; esac
  commit=$(git rev-parse --verify --quiet "$sha^{{commit}}" 2>/dev/null) || continue
  git cat-file -e "$commit:{CONFIG}" 2>/dev/null || continue
  [ -e "$common/agents/checked/$commit" ] && continue
  short=$(git rev-parse --short "$commit")
  echo "pre-push: $short carries {CONFIG} and has no passing check." >&2
  echo "pre-push: check out $short with a clean tree, run \`at check\`, fix what it reports, then push again." >&2
  echo "pre-push: the owner switches this off with: git config agents.checkRequired false" >&2
  exit 1
done
exit 0
"""


def hook_path(repo: Path) -> Path:
    return (repo / git(repo, "rev-parse", "--git-path", "hooks/pre-push").strip()).resolve()


def hook_state(repo: Path) -> str:
    """`ours`, `foreign` (another pre-push hook is there) or `none`."""
    try:
        text = hook_path(repo).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "none"
    return "ours" if HOOK_MARK in text else "foreign"


def install_hook(repo: Path, remove: bool = False) -> int:
    top = git(repo, "rev-parse", "--show-toplevel", check=False).strip()
    if not top:
        raise CheckError(f"{repo} is not a git checkout")
    repo = Path(top)
    path, state = hook_path(repo), hook_state(repo)
    if state == "foreign":
        raise CheckError(f"{path} is another pre-push hook; it stays as it is. To chain the check, save the hook text "
                         f"to a file with `at check --print-hook` and call that file from {path.name}")
    if remove:
        if state == "ours":
            path.unlink()
        print(f"at check: {'removed' if state == 'ours' else 'no hook at'} {path}")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HOOK, encoding="utf-8")
    path.chmod(0o755)
    print(f"at check: {'updated' if state == 'ours' else 'installed'} {path}")
    if not (repo / CONFIG).is_file():
        print(f"note: no {CONFIG} here yet; the hook asks for nothing until a pushed commit carries one")
    return 0


def doctor_findings(repo: Path) -> list[tuple[str, str]]:
    """`at doctor`: each checkout of `.local/repos.map` without a check list, so the push gate is off there. Nothing
    without a map; the hub itself (no product code) is not listed."""
    try:
        rows = (repo / ".local" / "repos.map").read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for row in rows:
        if ":" not in row or row.lstrip().startswith("#"):
            continue
        slug, path = (x.strip() for x in row.split(":", 1))
        checkout = Path(path).expanduser()
        if not (checkout / ".git").exists() or checkout.resolve() == repo.resolve():
            continue
        if (checkout / CONFIG).is_file():
            out.append(("OK", f"code repo {slug} has {CONFIG}"))
            try:
                hooked = hook_state(checkout) == "ours"
            except CheckError:
                hooked = True  # git could not answer: nothing to report
            if not hooked:
                out.append(("WARN", f"code repo {slug} has no pre-push check hook: a push from the owner's shell is not "
                                    f"checked (run `at check --install-hook` in {checkout})"))
        else:
            out.append(("WARN", f"code repo {slug} has no {CONFIG}: `at check` runs no commands there and a push "
                                "needs no check (add the file to turn the gate on)"))
    return out


def main(argv: list[str], repo: Path) -> int:
    p = argparse.ArgumentParser(prog="at check", description=__doc__.split("\n\n")[0])
    p.add_argument("--base", metavar="REV", help="base branch or revision (default: `base` in the list, else the default branch)")
    p.add_argument("--skip-commands", action="store_true", help="only measure the diff; writes no stamp when the list has commands")
    p.add_argument("--json", action="store_true")
    p.add_argument("--install-hook", action="store_true", help="write the git pre-push hook that asks for the stamp on every push")
    p.add_argument("--uninstall-hook", action="store_true", help="remove that hook")
    p.add_argument("--print-hook", action="store_true", help="print the hook text, to chain it from another pre-push hook")
    args = p.parse_args(argv)
    if args.print_hook:
        sys.stdout.write(HOOK)
        return 0
    if args.install_hook or args.uninstall_hook:
        try:
            return install_hook(repo, remove=args.uninstall_hook)
        except CheckError as exc:
            print(f"at check: {exc}", file=sys.stderr)
            return 2
    try:
        result = run(repo, args.base, args.skip_commands)
    except CheckError as exc:
        print(f"at check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else "\n".join(render(result)))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Path.cwd()))
