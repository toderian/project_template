#!/usr/bin/env python3
"""`at` — the agents-template CLI.

Subcommands:
  init         write the downstream seed into this repo (idempotent, never clobbers)
  doctor       check that this repo still matches the contract
  bootstrap    install the plugins into this machine's harnesses, write ~/.local/bin/at
  migrate      convert a legacy `_base/`/`playbooks/` downstream to the plugin layout
  ledger       wrapper: `sync` | `check` (both include the design trees) | `rotate-log <TASK_ID>|--all`
  design       wrapper: `sync` | `check` the design trees under docs/resources/<area>/design/
  explore      wrapper: exploratory-test ledger (`build` | `next` | `record`) and findings (`fingerprint` | `known`)
  task         `brief <TASK_ID> --phase N` | `brief --check FILE` (a hand-written brief) | `run-state init|check|show|set <TASK_ID>` | `log <TASK_ID> TEXT` | `tick <TASK_ID> --phase N|--acceptance` | `phase start|package|verdicts|commit <TASK_ID> N` (one `run` phase, a step per command) | `run <TASK_ID>` (scripted execute-plan) | `size <TASK_ID> --phase N|--final` | `report <TASK_ID>... [--since REV]` | `status [<ID>...]` (open runs, one line each)
  context      `[--transcript PATH | --session ID] [--segments] [--detail]`: what filled the context of one Claude Code
               session (default: the newest transcript of this checkout); exit 3 when there is none
  run-guard    `arm [--watch ...] <TASK_ID|state.md>...` | `status` | `disarm` | `watch`: keep this session from ending a
               turn mid-run; `--watch` adds a detached watchdog that restarts the session if its process dies;
               `context --transcript F`: exit 1 (context on stdout) when an armed, unsupervised run is past its budget
  pr           `merge <PR-URL> --task ID` | `stack <PR-URL> --branch NAME --task ID` | `stack --rebase|--push NAME --task ID` |
               `status --task ID`: the run's merge gate (hub PRs merge, code PRs need an owner merge grant), stacking
  notify       `<title> [--event KEY --session ID]`: send title + stdin body through the owner's notify command
  lease        `take <res> --ttl MIN [--for ID] [--restore] [--wait MIN]` | `release` | `list [--json]` | `clear <res> --restored` | `run <res> [--wait MIN] -- CMD` | `resources [--json]` | `take <res> --for ID [--serve]` (declared service or host): host-wide single-holder leases with a waiting queue; `.agents/resources.json` declares resources (default `suite` = full tests and heavy builds, which must run as `at lease run suite --wait 60 -- CMD`; `"suite": null` disables it)
  check        `[--base REV] [--skip-commands] [--json]`: the gate before a push of a code checkout: the commands of `.agents/checks.json`
               plus flags on what the branch adds (modules only tests import, round-named tests, large fixtures); a pass stamps HEAD.
               `--install-hook` | `--uninstall-hook`: the git pre-push hook that asks for that stamp on every push
  worktrees    `[prune [--yes]]`: this repo's worktrees; `prune --yes` removes the clean ones whose branch is merged or whose upstream is gone
  sessions     `[--notice]`: the live Claude Code sessions of this repo and its worktrees: status, name, folder, armed run, held leases
  job          `run --name N [--wait] -- CMD` | `wait N` | `list` | `stop N`: named detached jobs; one blocking wait (540 s, exit 124 = wait again)
  wait         `--file F --match RE [--fail RE]`: block until a line of a job log or run-folder file matches
  sup          `worktree|land|ready <TASK_ID>` and the supervisor commands (`at sup --help`): one worktree per task, a squash
               landing on the default branch, the readiness check, packs, workers, questions, the watcher
  models       `show` | `resolve <role> [--provider P] [--variant V] [--tier T] [--fallback]`: the provider, model and effort a role runs on
  dispatch     `enable` | `disable` | `status`: dispatch-first mode as this checkout's default (hooks/dispatch-mode.sh)
  addon        `list` | `status` | `enable <name>...` | `disable <name>...`: optional tools per repo
  reserve      wrapper: reserve an inbox idea or task filename
  repos-check  wrapper: validate `.config/repos.project.md`
  ruling       `add --class C --quote Q [--task ID] TEXT` | `list [--class C]`: the owner's standing answers, in
               `.agents/rulings.md`; never a permission
  seed-path    print the active agents-core seed AGENTS.md path
  version      print the agents-core plugin version

Exit codes: 0 ok, 1 errors, 2 usage. Python 3 stdlib only, no third-party imports.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Sibling modules (task_run, task_size, peer, addons, migrate) are imported lazily by name. Running
# this file puts lib/ on sys.path already; loading it another way (the tests use importlib) does not.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

MARKETPLACE = "agents-template"
DEFAULT_SOURCE = "toderian/project_template"
# Companion plugin: installed next to the marketplace on every bootstrap/update and enabled by
# the seed settings, never vendored. Claude installs it as a plugin from its own marketplace;
# Codex has no marketplace for it, so the skill goes in through the `skills` CLI (needs npx).
CAVEMAN_REPO = "JuliusBrussee/caveman"
CAVEMAN_MARKETPLACE = "caveman"
CAVEMAN_PLUGIN = f"caveman@{CAVEMAN_MARKETPLACE}"
CAVEMAN_SKILL = "caveman"
# The `skills` CLI (npm) that installs SKILL.md bundles for Codex. Pinned to a major so `npx`
# neither prompts to install it (`--yes`) nor silently picks up a breaking release.
SKILLS_CLI = "skills@1"
# Seed files that stay local: written by `at init` for the developer to edit, ignored by the
# managed .gitignore block, and never staged by `at migrate --commit`.
LOCAL_ONLY_SEED_PATHS = frozenset({".caveman.json"})
BEGIN_MARKER = "# BEGIN agents-template"
END_MARKER = "# END agents-template"
USER_RULES_BEGIN = "<!-- BEGIN agents-template user rules (written by `at update`; edits here are lost) -->"
USER_RULES_END = "<!-- END agents-template user rules -->"
MAX_AGENTS_MD_LINES = 200
# The project-slot form in the seed AGENTS.md. Only this exact opener counts as an
# unfilled slot, so prose that merely mentions the token does not keep doctor warning.
TODO_SLOT_MARKER = "<!-- TODO-FILL"

RESOLVER = r"""#!/usr/bin/env bash
# Resolver written by `at bootstrap` (agents-template). Safe to re-run.
# Prefers the newest installed plugin cache version across Claude and Codex,
# then the Codex marketplace checkout, then $AT_DEV_ROOT for development.
set -u

newest_plugin_cache() {
  python3 - "$HOME" <<'PY'
import pathlib, re, sys
home = pathlib.Path(sys.argv[1])
candidates = []
for harness, priority in ((".codex", 0), (".claude", 1)):
    base = home / harness / "plugins" / "cache" / "agents-template" / "agents-core"
    if not base.is_dir():
        continue
    for version in base.iterdir():
        executable = version / "bin" / "at"
        if version.is_dir() and executable.is_file():
            key = tuple(int(part) for part in re.findall(r"\d+", version.name)) or (0,)
            candidates.append((key, priority, str(executable)))
if candidates:
    print(max(candidates)[2])
PY
}

candidates=()
cached="$(newest_plugin_cache)" && [ -n "$cached" ] && candidates+=("$cached")
candidates+=("$HOME/.codex/.tmp/marketplaces/agents-template/plugins/agents-core/bin/at")
[ -n "${AT_DEV_ROOT:-}" ] && candidates+=("$AT_DEV_ROOT/plugins/agents-core/bin/at")

for candidate in "${candidates[@]}"; do
  [ -x "$candidate" ] && exec "$candidate" "$@"
done

echo "at: agents-core not installed (Claude: claude plugin install agents-core@agents-template; Codex: codex plugin add agents-core@agents-template)" >&2
exit 1
"""


# --------------------------------------------------------------------------- #
# paths and small helpers
# --------------------------------------------------------------------------- #

def die(message: str, code: int = 1) -> None:
    print(f"at: {message}", file=sys.stderr)
    raise SystemExit(code)


def core_root() -> Path:
    """The agents-core plugin root (the parent of this file's lib/ dir)."""
    return Path(__file__).resolve().parents[1]


def repo_root() -> Path:
    """The git toplevel of the current directory."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        die("git is not on PATH")
    if out.returncode != 0:
        die("not inside a git repository (run `git init` first)")
    return Path(out.stdout.strip()).resolve()


def version() -> str:
    manifest = core_root() / ".claude-plugin" / "plugin.json"
    return json.loads(manifest.read_text())["version"]


def _version_key(name: str) -> tuple:
    """Sort key for a plugin cache directory name, numeric part by part."""
    parts = re.findall(r"\d+", name)
    return tuple(int(p) for p in parts) or (0,)


def _run_capture(cmd: list[str], timeout: int = 15) -> subprocess.CompletedProcess | None:
    """Run a read-only harness query and return None when it cannot be executed."""
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, check=False, timeout=timeout,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _run_json(cmd: list[str]) -> object | None:
    proc = _run_capture(cmd)
    if proc is None or proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None


def cached_plugins_for_harness(harness: str, home: Path | None = None) -> dict[str, list[str]]:
    """Return versioned agents-template cache entries for one harness."""
    if harness not in {"claude", "codex"}:
        raise ValueError(f"unknown harness: {harness}")
    home = home or Path.home()
    cache = home / f".{harness}" / "plugins" / "cache" / MARKETPLACE
    found: dict[str, list[str]] = {}
    if not cache.is_dir():
        return found
    for plugin in sorted(path for path in cache.iterdir() if path.is_dir()):
        versions = sorted(
            (version.name for version in plugin.iterdir() if version.is_dir()),
            key=_version_key,
        )
        if versions:
            found[plugin.name] = versions
    return found


def cli_plugin_inventory(harness: str) -> dict[str, dict] | None:
    """Installed plugins reported by a harness, or None when the query failed."""
    if harness == "claude":
        data = _run_json(["claude", "plugin", "list", "--json"])
        if not isinstance(data, list):
            return None
        records = data
        out = {}
        for record in records:
            if not isinstance(record, dict):
                continue
            plugin_id = str(record.get("id", ""))
            if not plugin_id.endswith(f"@{MARKETPLACE}"):
                continue
            name = plugin_id.rsplit("@", 1)[0]
            current = out.get(name)
            version_name = str(record.get("version", ""))
            if current is None or _version_key(version_name) > _version_key(str(current.get("version", ""))):
                out[name] = {
                    "version": version_name,
                    "enabled": record.get("enabled") is True,
                    "install_path": record.get("installPath"),
                }
        return out
    if harness == "codex":
        # Without the filter Codex first downloads its whole remote catalogue, which takes minutes on a cold cache.
        data = _run_json(["codex", "plugin", "list", "--marketplace", MARKETPLACE, "--json"])
        if not isinstance(data, dict) or not isinstance(data.get("installed"), list):
            return None
        records = data["installed"]
        out = {}
        for record in records:
            if not isinstance(record, dict) or record.get("marketplaceName") != MARKETPLACE:
                continue
            name = str(record.get("name", ""))
            if not name:
                continue
            marketplace_source = record.get("marketplaceSource")
            out[name] = {
                "version": str(record.get("version", "")),
                "enabled": record.get("enabled") is True,
                "installed": record.get("installed") is True,
                "source_type": (
                    marketplace_source.get("sourceType")
                    if isinstance(marketplace_source, dict) else None
                ),
            }
        return out
    raise ValueError(f"unknown harness: {harness}")


def find_tasks_root() -> Path | None:
    """Locate the installed agents-tasks plugin root, or None.

    Order: $AT_TASKS_ROOT; a sibling plugin dir in a source checkout; then the
    newest semantic version across both harness caches (Claude wins a version tie);
    finally the cache sibling resolved relative to this file, which keeps working
    when the harness cache does not live under $HOME (CLAUDE_CONFIG_DIR, CODEX_HOME).
    """
    env = os.environ.get("AT_TASKS_ROOT")
    if env:
        path = Path(env).expanduser()
        return path if (path / "skills").is_dir() else None
    sibling = core_root().parent / "agents-tasks"
    if (sibling / "skills").is_dir():
        return sibling
    home = Path.home()
    candidates = []
    for harness in ("codex", "claude"):
        versions = cached_plugins_for_harness(harness, home).get("agents-tasks", [])
        for installed_version in versions:
            candidate = (
                home / f".{harness}" / "plugins" / "cache" / MARKETPLACE
                / "agents-tasks" / installed_version
            )
            if (candidate / "skills").is_dir():
                candidates.append((
                    _version_key(installed_version), harness == "claude", candidate,
                ))
    if candidates:
        return max(candidates, key=lambda item: (item[0], item[1]))[2]
    cached = core_root().parents[1] / "agents-tasks"
    if cached.is_dir():
        versions = [d for d in cached.iterdir() if (d / "skills").is_dir()]
        if versions:
            return max(versions, key=lambda d: _version_key(d.name))
    return None


def tasks_root() -> Path:
    """Like find_tasks_root(), but exits with an actionable message."""
    found = find_tasks_root()
    if found is None:
        die("agents-tasks is not installed "
            "(Claude: claude plugin install agents-tasks@agents-template; "
            "Codex: codex plugin add agents-tasks@agents-template; "
            "or set AT_TASKS_ROOT)")
    return found


# --------------------------------------------------------------------------- #
# seed writers
# --------------------------------------------------------------------------- #

def write_seed_file(src: Path, dst: Path, overwrite: bool) -> str:
    """Copy `src` to `dst`, preserving its mode bits. Returns 'created', 'updated' or 'kept'."""
    data = src.read_bytes()
    if dst.exists():
        if not overwrite or dst.read_bytes() == data:
            return "kept"
        dst.write_bytes(data)
        shutil.copymode(src, dst)
        return "updated"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    shutil.copymode(src, dst)
    return "created"


def merge_managed_block(dst_path: Path, block_text: str,
                        begin: str = BEGIN_MARKER, end: str = END_MARKER) -> str:
    """Replace the `begin`..`end` block in `dst_path`, or append one.

    Markers must be whole lines, so a differently-worded legacy block (e.g.
    `# BEGIN agents-template merge rules`) is left alone for `at migrate`.
    Everything outside the markers is preserved byte for byte.
    Returns 'created', 'merged' or 'kept'.
    """
    existed = dst_path.exists()
    text = dst_path.read_text() if existed else ""
    block = f"{begin}\n{block_text.strip(chr(10))}\n{end}"
    lines = text.splitlines(keepends=True)
    start = stop = None
    for index, line in enumerate(lines):
        if start is None:
            if line.strip() == begin:
                start = index
        elif line.strip() == end:
            stop = index
            break
    if start is not None and stop is None:
        die(f"{dst_path}: found `{begin}` at line {start + 1} without a matching `{end}`; "
            "repair or remove the block by hand, then run the command again")
    if start is not None and stop is not None:
        new_text = "".join(lines[:start]) + block + "\n" + "".join(lines[stop + 1:])
    else:
        prefix = text
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        if prefix and not prefix.endswith("\n\n"):
            prefix += "\n"
        new_text = prefix + block + "\n"
    if existed and new_text == text:
        return "kept"
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text(new_text)
    return "merged" if existed else "created"


def user_rules_source(home: Path) -> Path:
    """The shared rules of the newest agents-core: `at update` still runs the code it started with."""
    root, best = core_root(), _version_key(version())
    for harness in ("claude", "codex"):
        for name in cached_plugins_for_harness(harness, home).get("agents-core", []):
            candidate = home / f".{harness}" / "plugins" / "cache" / MARKETPLACE / "agents-core" / name
            if _version_key(name) > best and (candidate / "seed" / "user-rules.md").is_file():
                root, best = candidate, _version_key(name)
    return root / "seed" / "user-rules.md"


def install_user_rules(harness: str, home: Path | None = None) -> int:
    """Write the shared rules as a managed block in the harness's user-level instructions file.

    Every session of this user loads that file, in repositories without the seed too. Text outside
    the block is kept. Returns the number of failures, so a broken block does not end the update.
    """
    import model_policy  # lib/model_policy.py, next to this file

    home = home or Path.home()
    target = (_claude_config_dir(home) / "CLAUDE.md" if harness == "claude"
              else model_policy.codex_home() / "AGENTS.md")
    try:
        state = merge_managed_block(target, user_rules_source(home).read_text(), USER_RULES_BEGIN, USER_RULES_END)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"shared rules: {target}: {exc}", file=sys.stderr)
        return 1
    except SystemExit:  # die() has already named the file and the missing marker
        return 1
    print(f"shared rules: {state} {target}")
    return set_subagent_default(home) if harness == "claude" else 0


def set_subagent_default(home: Path) -> int:
    """Give the user-level Claude settings the seed's default subagent model; a value already set stays.

    Only this one key: `merge_settings_json` would also edit the user's own permission rules.
    Returns the number of failures; a file that cannot be read as settings is left alone.
    """
    name = "CLAUDE_CODE_SUBAGENT_MODEL"
    path = _claude_config_dir(home) / "settings.json"
    try:
        model = json.loads((core_root() / "seed" / "settings.json").read_text())["env"][name]
        raw = path.read_text() if path.exists() else ""
        data = json.loads(raw) if raw.strip() else {}
        env = data.setdefault("env", {}) if isinstance(data, dict) else None
        if not isinstance(env, dict):
            raise ValueError("the file and its `env` must be JSON objects")
        if name not in env:
            env[name] = model
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    except (OSError, ValueError, KeyError) as exc:
        print(f"default subagent model: {path}: {exc}; fix it by hand, then run the command again", file=sys.stderr)
        return 1
    print(f"default subagent model: {env[name]} ({path})")
    return 0


RETIRED_DENY_RULES = frozenset({
    # Claude's permission engine only matches `Edit(path)` for write tools, so
    # a `Write(...)` deny entry is a silent no-op that just prints a warning.
    # `Edit(./.creds/**)` already covers the intent; drop this if an
    # already-seeded repo still carries it.
    "Write(./.creds/**)",
    # Seeded until 1.8.0. A deny rule cannot be overridden by an allow rule, so it stopped every
    # session from reading a credential the task needs, which the seed AGENTS.md permits. Writes
    # stay denied, and the hooks still refuse to stage or commit anything under `.creds/`.
    "Read(./.creds/**)",
    # Seeded until 1.37.0. It also matched `--force-with-lease=<branch>:<sha>`, which the push hook lets through.
    "Bash(git push --force*)",
})
# A retired deny rule that still has a job: what takes its place wherever it is removed. A bare `--force` or `-f`,
# before or after the remote; the hook is the guard, these are the second layer.
DENY_REPLACEMENTS = {
    "Bash(git push --force*)": (
        "Bash(git push --force)", "Bash(git push --force *)", "Bash(git push * --force)",
        "Bash(git push * --force *)", "Bash(git push * -f)", "Bash(git push * -f *)"),
}
# Rules of the other lists the seed carried once and dropped. Adoption only adds, so without this a repo keeps them.
RETIRED_RULES = {
    "deny": RETIRED_DENY_RULES,
    # `at pr ready` runs the shell commands of `.agents/checks.json`, which no hook sees: it is not pre-approved.
    "allow": frozenset({"Bash(at pr ready:*)"}),
    # Seeded 2026-11-10 to 2026-12-03. The push hook and the owner's git rules decide a protected push now; the
    # leftover ask rule made the owner confirm a push they had just asked for.
    # Only a string an earlier seed shipped in this list is removed; anything else may be the owner's own
    # confirmation. In `ask` from 04fa803 (1.6.0) up to 167f005 (1.21.0), gone in 9823950 (1.24.1).
    "ask": frozenset({"Bash(git *agents.allowProtectedPush*)"}),
}


def retired_permission_rules(settings: dict) -> list[str]:
    """Retired seed rules the repo's settings still carry, as `kind: rule`."""
    have = settings.get("permissions")
    have = have if isinstance(have, dict) else {}
    return [f"{kind}: {rule}" for kind, rules in RETIRED_RULES.items()
            for rule in (have.get(kind) if isinstance(have.get(kind), list) else []) if rule in rules]


# `permissions` lists `at init` unions the seed's rules into, and `at doctor` checks.
MANAGED_PERMISSION_LISTS = ("allow", "deny", "ask")


def missing_permission_rules(settings: dict, seed_json: dict) -> list[str]:
    """Seed `permissions.allow` / `.deny` / `.ask` rules the repo's settings do not carry, as `kind: rule`."""
    have = settings.get("permissions")
    have = have if isinstance(have, dict) else {}
    missing = []
    for kind in MANAGED_PERMISSION_LISTS:
        current = have.get(kind)
        current = current if isinstance(current, list) else []
        for rule in (seed_json.get("permissions") or {}).get(kind) or []:
            if rule not in current:
                missing.append(f"{kind}: {rule}")
    return missing


def missing_seed_env(settings: dict, seed_json: dict) -> list[str]:
    """Seed `env` names the repo's settings do not set (a repo's own value for a name counts as set).

    `GIT_EDITOR=true`: an agent's shell has no terminal, so a `git commit` without `-m`, a merge or
    a `rebase --continue` that opens an editor hangs until the command times out."""
    have = settings.get("env")
    have = have if isinstance(have, dict) else {}
    return [name for name in (seed_json.get("env") or {}) if name not in have]


def merge_settings_json(dst_path: Path, seed_json: dict) -> str:
    """Deep-merge only the keys this template manages; never drop user keys.

    Managed: `extraKnownMarketplaces` and `enabledPlugins` (missing keys added),
    `permissions.allow`, `.deny` and `.ask` (union, existing order kept; retired
    rules dropped),
    `statusLine` and `autoCompactWindow` (each set only if the repo has none — never replaces
    the repo's own value), and each `env` name the same way.
    Returns 'created', 'merged' or 'kept'.
    """
    existed = dst_path.exists()
    data: dict = {}
    if existed:
        raw = dst_path.read_text()
        if raw.strip():
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                die(f"{dst_path}: invalid JSON ({exc}); fix it by hand, then re-run `at init`")
        if not isinstance(data, dict):
            die(f"{dst_path}: expected a JSON object at the top level")
    before = json.dumps(data, sort_keys=True)

    for key in ("extraKnownMarketplaces", "enabledPlugins"):
        wanted = seed_json.get(key) or {}
        if not wanted:
            continue
        bucket = data.setdefault(key, {})
        if not isinstance(bucket, dict):
            die(f"{dst_path}: fix by hand: `{key}` must be a JSON object")
        for name, value in wanted.items():
            bucket.setdefault(name, value)

    for kind in MANAGED_PERMISSION_LISTS:
        wanted_rules = (seed_json.get("permissions") or {}).get(kind) or []
        if not wanted_rules:
            continue
        permissions = data.setdefault("permissions", {})
        if not isinstance(permissions, dict):
            die(f"{dst_path}: fix by hand: `permissions` must be a JSON object")
        current = permissions.setdefault(kind, [])
        if not isinstance(current, list):
            die(f"{dst_path}: fix by hand: `permissions.{kind}` must be a list")
        for rule in wanted_rules:
            if rule not in current:
                current.append(rule)

    existing_permissions = data.get("permissions")
    for kind, retired in RETIRED_RULES.items():
        if isinstance(existing_permissions, dict) and isinstance(existing_permissions.get(kind), list):
            rules = existing_permissions[kind]
            replaced = [new for old in rules if old in retired for new in DENY_REPLACEMENTS.get(old, ())]
            if kind == "allow":
                for old in dict.fromkeys(rule for rule in rules if rule in retired):
                    print(f"{dst_path.name}: removed the {kind} rule `{old}`")
            rules[:] = [rule for rule in rules if rule not in retired]
            rules.extend(new for new in dict.fromkeys(replaced) if new not in rules)
            for old, new in DENY_REPLACEMENTS.items():
                if new[0] in replaced:  # the owner may have typed this rule: name it, so it can be put back
                    print(f"{dst_path.name}: removed the {kind} rule `{old}`, wrote "
                          + ", ".join(f"`{rule}`" for rule in new))

    for key in ("statusLine", "autoCompactWindow"):
        if key in seed_json and key not in data:
            data[key] = seed_json[key]

    if seed_json.get("env"):
        env = data.setdefault("env", {})
        if not isinstance(env, dict):
            die(f"{dst_path}: fix by hand: `env` must be a JSON object")
        for name, value in seed_json["env"].items():
            env.setdefault(name, value)

    if existed and json.dumps(data, sort_keys=True) == before:
        return "kept"
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text(json.dumps(data, indent=2) + "\n")
    return "merged" if existed else "created"


# --------------------------------------------------------------------------- #
# at init
# --------------------------------------------------------------------------- #

def _copy_tree(src: Path, dst_root: Path, report: list, repo: Path) -> None:
    for path in sorted(src.rglob("*")):
        if path.is_dir():
            continue
        target = dst_root / path.relative_to(src)
        report.append((str(target.relative_to(repo)), write_seed_file(path, target, overwrite=False)))


# sha256 of every seed/statusline.sh shipped so far (`git log --follow`): a repo's copy with one of these was never
# edited, so `at init` may replace it. Add the new hash whenever the seed file changes:
# `git show <rev>:plugins/agents-core/seed/statusline.sh | sha256sum` (LF endings; a repo's CRLF is normalised).
STATUSLINE_SEED_HASHES = frozenset({
    "cf4112ffc7a4347d00715833d6f00043b2e65e1555ff68c7f8115863e2c05932",
    "936496a13d59faab04233c46dcac0dce7c04b51d135cff1058a255c3a16e2925",
    "0d4fc02bd1532581b2c174fae24b13ee7c09f92cefbff98aa2784f1d7f137adc",
    "f2c313f807d26f2195d8497b9e3553cc7cb083bfb33fb976a203a74a65c15560",
    "3f7db661577f366eff3df2c3797a60a5d88647f5c9468bc0c389865211e98a5f",
    "091e892db8e3a65300eda3921273846955b586e546c60e92ef5d272ffa689254",
})


def _lf(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def older_seed_statusline(path: Path) -> bool:
    """Whether `path` is an unedited copy of a seed statusline, current or older (line endings aside).

    A link is not: a refresh would write through it."""
    if path.is_symlink() or not path.is_file():
        return False
    return hashlib.sha256(_lf(path)).hexdigest() in STATUSLINE_SEED_HASHES


def seed_repo(repo: Path, with_tasks: bool = False, with_artifacts: bool = False,
              with_workbooks: bool = False, with_repos: bool = False) -> list[tuple[str, str]]:
    """Write the downstream seed into `repo`. Returns a (path, status) report."""
    seed = core_root() / "seed"
    report: list[tuple[str, str]] = []

    for name in ("AGENTS.md", "CLAUDE.md"):
        report.append((name, write_seed_file(seed / name, repo / name, overwrite=False)))

    statusline = repo / ".claude" / "statusline.sh"
    report.append((".claude/statusline.sh", write_seed_file(
        seed / "statusline.sh", statusline, overwrite=older_seed_statusline(statusline))))

    settings = json.loads((seed / "settings.json").read_text())
    if with_tasks:
        settings["enabledPlugins"][f"agents-tasks@{MARKETPLACE}"] = True
    report.append((".claude/settings.json",
                   merge_settings_json(repo / ".claude" / "settings.json", settings)))

    report.append((".gitignore", merge_managed_block(
        repo / ".gitignore", (seed / "gitignore.block").read_text())))
    report.append((".gitattributes", merge_managed_block(
        repo / ".gitattributes", (seed / "gitattributes.block").read_text())))

    # generated role mirrors for Codex — always refreshed from the plugin
    for toml in sorted((core_root() / "codex" / "agents").glob("*.toml")):
        dst = repo / ".codex" / "agents" / toml.name
        report.append((f".codex/agents/{toml.name}", write_seed_file(toml, dst, overwrite=True)))

    # local caveman switch: gitignored, edited (never committed) to turn terse mode off. Seeded
    # with a null mode so it inherits the user-level config (caveman's own default is "full")
    # instead of overriding a machine-wide opt-out.
    report.append((".caveman.json", write_seed_file(
        seed / "caveman.json", repo / ".caveman.json", overwrite=False)))

    # plan scratchpad — several skills write their working plans here
    plans_keep = repo / "docs" / "_plans" / ".gitkeep"
    if plans_keep.exists():
        report.append(("docs/_plans/.gitkeep", "kept"))
    else:
        plans_keep.parent.mkdir(parents=True, exist_ok=True)
        plans_keep.write_text("")
        report.append(("docs/_plans/.gitkeep", "created"))

    if with_tasks or with_artifacts or with_workbooks or with_repos:
        tseed = tasks_root() / "seed"
        if with_tasks:
            _copy_tree(tseed / "docs", repo / "docs", report, repo)
        if with_artifacts:
            report.append(("artifacts/README.md", write_seed_file(
                tseed / "artifacts" / "README.md", repo / "artifacts" / "README.md", overwrite=False)))
        if with_workbooks:
            report.append(("workbooks/README.md", write_seed_file(
                tseed / "workbooks" / "README.md", repo / "workbooks" / "README.md", overwrite=False)))
        if with_repos:
            report.append((".config/repos.project.md", write_seed_file(
                tseed / ".config" / "repos.project.md",
                repo / ".config" / "repos.project.md", overwrite=False)))
    return report


def cmd_init(args: argparse.Namespace) -> int:
    report = seed_repo(repo_root(), with_tasks=args.with_tasks, with_artifacts=args.with_artifacts,
                       with_workbooks=args.with_workbooks, with_repos=args.with_repos)
    for rel, status in report:
        print(f"{status:>7}  {rel}")
    print("at init: done — fill the Project section of AGENTS.md, then run `at doctor`.")
    return 0


# --------------------------------------------------------------------------- #
# at doctor
# --------------------------------------------------------------------------- #

# Skill ids deleted from the plugins; `at doctor` warns while a downstream AGENTS.md still routes
# to one. Append, never remove (the successor is documented in adopting-updates.md §"Removed skill ids").
REMOVED_SKILL_IDS = (
    "agents-core:grill-me", "agents-extras:grill-with-docs", "agents-core:research",
    "agents-core:task-spec-workflow", "agents-tasks:prd-to-plan",
)

# A ledger warning repeated for at least this many tasks prints as one doctor line.
LEDGER_GROUP_MIN = 4


def _group_ledger_warnings(warnings: list[str]) -> list[str]:
    """Collapse warnings that differ only in the task they name.

    `at ledger check` prints one line per task; a repo with a hundred oversized
    tasks would bury every other finding. Lines are keyed by their text with
    quoted names, task ids and task-file paths masked; a key seen
    LEDGER_GROUP_MIN times or more becomes one line with a count and three
    examples, placed where its first member was. Everything else is unchanged.
    """
    def key_of(line: str) -> str:
        key = re.sub(r"'[^']*'", "'…'", line)
        key = re.sub(r"docs/tasks_manager/\S+", "<file>", key)
        return re.sub(r"\b[A-Z][A-Z0-9]*-[0-9]{3,}\b", "<ID>", key)

    groups: dict[str, list[str]] = {}
    for line in warnings:
        groups.setdefault(key_of(line), []).append(line)
    out, done = [], set()
    for line in warnings:
        key = key_of(line)
        members = groups[key]
        if len(members) < LEDGER_GROUP_MIN:
            out.append(line)
        elif key not in done:
            done.add(key)
            names = [m.group(1) for m in (re.search(r"'([^']*)'", member) for member in members) if m]
            examples = f" (e.g. {', '.join(names[:3])})" if names else ""
            out.append(f"{len(members)} × {key}{examples}")
    return out


def _ledger_findings(repo: Path, findings: list) -> None:
    script = None
    found = find_tasks_root()
    if found is not None:
        script = found / "skills" / "task-ledger" / "scripts" / "sync_todo_ledgers.py"
    if script is None or not script.exists():
        findings.append(("WARN", "docs/tasks_manager/ exists but agents-tasks is not installed; "
                                 "skipped the ledger check"))
        return
    proc = subprocess.run([sys.executable, str(script), "--check", "--root", str(repo)],
                          capture_output=True, text=True, check=False)
    messages = [line for line in (proc.stderr + proc.stdout).splitlines() if line.strip()]
    warnings = [line for line in messages if line.startswith("WARNING:")]
    for text in _group_ledger_warnings([line[len("WARNING:"):].strip() for line in warnings]):
        findings.append(("WARN", f"ledger: {text}"))
    if proc.returncode != 0:
        problems = [line for line in messages if not line.startswith("WARNING:")]
        for line in problems:
            findings.append(("ERROR", f"ledger: {line}"))
        if not problems:
            findings.append(("ERROR", "ledger: `at ledger check` failed"))
    elif not warnings:
        findings.append(("OK", "task ledgers are valid"))


def _design_findings(repo: Path, findings: list) -> None:
    found = find_tasks_root()
    script = found / "skills" / "knowledge-base" / "scripts" / "design_tree.py" if found else None
    if script is None or not script.exists():
        return  # an agents-tasks without the design check: nothing to report
    proc = subprocess.run([sys.executable, str(script), "--check", "--root", str(repo)],
                          capture_output=True, text=True, check=False)
    for line in (proc.stderr + proc.stdout).splitlines():
        if line.startswith("WARNING:"):
            findings.append(("WARN", f"design: {line[len('WARNING:'):].strip()}"))
        elif line.startswith("ERROR:"):
            findings.append(("ERROR", f"design: {line[len('ERROR:'):].strip()}"))
    if proc.returncode == 0:
        findings.append(("OK", "design trees are valid"))
    elif not any(level == "ERROR" and text.startswith("design:") for level, text in findings):
        findings.append(("ERROR", "design: `at design check` failed"))


def routing_rows(text: str) -> list[str]:
    """The `## Routing table` body rows of an AGENTS.md, in order (header rows included)."""
    rows, inside = [], False
    for line in text.splitlines():
        if line.startswith("## Routing table"):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if inside and line.startswith("|"):
            rows.append(line.strip())
    return rows


def routing_keys(rows: list[str]) -> list[str]:
    """The first cell of each routing row: the 'Your task' key. Separators dropped."""
    keys = []
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        if not cells or not cells[0] or set(cells[0]) <= set("-: "):
            continue
        keys.append(cells[0])
    return keys


def seed_drift(repo_agents_md: str) -> tuple[str, list[str]]:
    """Compare a repo's routing table against the plugin seed's.

    Returns (status, detail) where status is one of:
      "current"  — the repo routes every row the seed does
      "behind"   — detail lists the seed row keys the repo is missing
      "none"     — the repo has no routing table at all
      "unknown"  — the plugin ships no seed to compare against
    """
    seed = core_root() / "seed" / "AGENTS.md"
    if not seed.is_file():
        return ("unknown", [])
    wanted = routing_keys(routing_rows(seed.read_text()))
    if not wanted:
        return ("unknown", [])
    have = set(routing_keys(routing_rows(repo_agents_md)))
    if not have:
        return ("none", [])
    missing = [key for key in wanted if key not in have]
    return ("behind", missing) if missing else ("current", [])


CONTRACT_SECTION = "## Autonomy and git"
# Downstream lines that take back what the seed section grants.
CONTRADICTIONS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"human[ -]actions?\b.{0,80}\bpush|\bpush.{0,80}\bhuman[ -]actions?\b",
    r"commit locally at L1",
    r"\bdefault autonomy is L1\b",  # the seed line up to 1.37.0; L1 allowed no push
    r"\bno push(es)?(?=\s*([.;,]|$|without\b|and no\b))",  # "no pushes to main" is a rule of its own
    r"\bpush(es)? only (when|if|after) (the )?(owner|user|human) (asks|says|approves)",
    r"\b(all|every) push(es)? (requires?|needs?) .{0,30}\b(approval|permission|confirmation)\b",
    r"\bnever push(es)?(?=\s*([.;]|$|without))",  # "never push to master" is a rule of its own
))


def _plain_words(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "


def _contract_section(text: str) -> list[str] | None:
    """The lines under the section heading, up to the next `## ` heading; None without the heading."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.rstrip() == CONTRACT_SECTION), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start + 1:end]


def missing_contract_bullets(mine: list[str]) -> list[tuple[str, str]]:
    """(name, exact text) of each seed bullet the section `mine` lacks.

    A bullet is known by its bold lead phrase, else by its first six words.
    """
    try:
        seed = _contract_section((core_root() / "seed" / "AGENTS.md").read_text()) or []
    except OSError:
        return []
    bullets: list[list[str]] = []
    inside = False
    for line in seed:
        if line.startswith("- "):
            bullets.append([line])
            inside = True
        elif inside and line.startswith("  "):
            bullets[-1].append(line)
        else:
            inside = False
    have = _plain_words("\n".join(mine))
    missing = []
    for bullet in bullets:
        flat = " ".join(line.strip() for line in bullet)[2:]
        lead = re.match(r"\*\*(.+?)\*\*", flat)
        name = lead[1] if lead else " ".join(flat.split()[:6])
        if _plain_words(name) not in have:
            missing.append((name, "\n".join(bullet)))
    return missing


def contradicting_lines(text: str) -> list[tuple[int, str]]:
    """(line number, line) of each line that contradicts the seed; a phrase may wrap onto the next line."""
    lines = text.splitlines()
    found = []
    for index, line in enumerate(lines):
        here = line.replace("*", "")
        after = lines[index + 1].strip() if index + 1 < len(lines) else ""
        if re.match(r"[-#|+]|\* |\d+\. ", after):  # a new item or block, not the rest of this sentence
            after = ""
        joined = f"{here} {after.replace('*', '')}".rstrip()
        for pattern in CONTRADICTIONS:
            # a match that starts on the next line is reported there
            if any(m.start() < len(here) for m in pattern.finditer(joined)):
                found.append((index + 1, line.strip()))
                break
    return found


def contract_findings(text: str, seeded: bool) -> list[tuple[str, str]]:
    """Doctor warnings on the repo's contract. AGENTS.md is the owner's: nothing here writes it."""
    out = [f"AGENTS.md:{number} contradicts the seed: {line}" for number, line in contradicting_lines(text)]
    if seeded:
        mine = _contract_section(text)
        if mine is None:
            out.append(f'AGENTS.md has no "{CONTRACT_SECTION}" section; copy it from `at seed-path`')
        else:
            out += [f'AGENTS.md "{CONTRACT_SECTION}" misses the seed bullet "{name}"; add to that section:\n{exact}'
                    for name, exact in missing_contract_bullets(mine)]
    return [("WARN", line) for line in out]


def asked_allow_findings(settings: dict, seed_json: dict) -> list[tuple[str, str]]:
    """A repo's `ask` rule that the seed allows. No seed shipped it in `ask`, so it is reported, never removed."""
    have = settings.get("permissions")
    have = have.get("ask") if isinstance(have, dict) else None
    allowed = (seed_json.get("permissions") or {}).get("allow") or []
    return [("WARN", f".claude/settings.json: `{rule}` is in `ask` and asks even in bypass mode; remove it from "
                     "ask if you do not want the prompt")
            for rule in (have if isinstance(have, list) else []) if rule in allowed]


def statusline_findings(repo: Path) -> list[tuple[str, str]]:
    path = repo / ".claude" / "statusline.sh"
    seed = core_root() / "seed" / "statusline.sh"
    if not path.is_file() or not seed.is_file() or _lf(path) == _lf(seed):
        return []
    if older_seed_statusline(path):
        return [("WARN", "older template statusline in .claude/statusline.sh; `at init` refreshes it")]
    if b"run-guard status --line" in path.read_bytes():
        return []
    return [("WARN", f"customised statusline: run row missing (.claude/statusline.sh; compare {seed})")]


def _repo_doctor_findings(repo: Path) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []

    claude_md = repo / "CLAUDE.md"
    if not claude_md.exists():
        findings.append(("ERROR", "CLAUDE.md is missing (run `at init`)"))
    else:
        lines = [line.strip() for line in claude_md.read_text().splitlines() if line.strip()]
        if lines and lines[0] == "@AGENTS.md":
            findings.append(("OK", "CLAUDE.md imports AGENTS.md"))
        else:
            findings.append(("ERROR", "CLAUDE.md must start with `@AGENTS.md`"))

    agents_md = repo / "AGENTS.md"
    if not agents_md.exists():
        findings.append(("ERROR", "AGENTS.md is missing (run `at init`)"))
    else:
        text = agents_md.read_text()
        count = len(text.splitlines())
        if count <= MAX_AGENTS_MD_LINES:
            findings.append(("OK", f"AGENTS.md is {count} lines"))
        else:
            findings.append(("WARN", f"AGENTS.md is {count} lines "
                                     f"(> {MAX_AGENTS_MD_LINES}); move detail into skills or docs"))
        slots = text.count(TODO_SLOT_MARKER)
        if slots:
            findings.append(("WARN", f"AGENTS.md still has {slots} TODO-FILL project slot(s) to fill "
                                     "(see the `agents-core:setup-project` skill)"))
        else:
            findings.append(("OK", "AGENTS.md project slots are filled"))
        status, missing = seed_drift(text)
        findings += contract_findings(text, status in ("behind", "current") or _contract_section(text) is not None)
        if status == "behind":
            findings.append(("WARN", f"AGENTS.md routing table is {len(missing)} row(s) behind the "
                                     f"plugin seed: {'; '.join(missing)} "
                                     "(run the agents-core:setup-project skill to adopt them)"))
        elif status == "current":
            findings.append(("OK", "AGENTS.md routing table matches the plugin seed"))
        removed = [sid for sid in REMOVED_SKILL_IDS if f"`{sid}`" in text or f"/{sid}" in text or f"${sid}" in text]
        if removed:
            findings.append(("WARN", f"AGENTS.md routes to a removed skill: {', '.join(removed)} "
                                     "(successors: agents-core:setup-project references/adopting-updates.md "
                                     "§\"Removed skill ids\")"))

    legacy = [name for name in ("_base", "playbooks") if (repo / name).is_dir()]
    if legacy:
        findings.append(("ERROR", f"legacy template layout: {', '.join(name + '/' for name in legacy)} "
                                  "still present — run `at migrate`"))
    else:
        findings.append(("OK", "no legacy `_base/` or `playbooks/` tree"))

    findings += statusline_findings(repo)

    settings_path = repo / ".claude" / "settings.json"
    try:
        seed_settings = json.loads((core_root() / "seed" / "settings.json").read_text())
    except (OSError, ValueError):
        seed_settings = {}  # incomplete plugin cache: fall back to the one plugin that must exist
    wanted_plugins = sorted(seed_settings.get("enabledPlugins") or {f"agents-core@{MARKETPLACE}": True})
    if not settings_path.exists():
        findings.append(("WARN", ".claude/settings.json is missing; plugins will not auto-install "
                                 "(run `at init`)"))
    else:
        try:
            settings = json.loads(settings_path.read_text() or "{}")
        except json.JSONDecodeError as exc:
            settings = None
            findings.append(("ERROR", f".claude/settings.json is not valid JSON ({exc})"))
        if settings is not None:
            enabled = settings.get("enabledPlugins") or {}
            for key in wanted_plugins:
                if enabled.get(key) is True:
                    findings.append(("OK", f"{key} is enabled in .claude/settings.json"))
                else:
                    findings.append(("WARN", f"{key} is not enabled in .claude/settings.json "
                                             "(run `at init`)"))
            missing_rules = missing_permission_rules(settings, seed_settings)
            if missing_rules:
                findings.append(("WARN", f".claude/settings.json is missing {len(missing_rules)} seed "
                                         f"permission rule(s): {'; '.join(missing_rules)} "
                                         "(run `at init`)"))
            elif seed_settings.get("permissions"):
                findings.append(("OK", ".claude/settings.json carries the seed permission rules"))
            findings += asked_allow_findings(settings, seed_settings)
            retired_rules = retired_permission_rules(settings)
            if retired_rules:
                findings.append(("WARN", f".claude/settings.json carries {len(retired_rules)} permission rule(s) the seed "
                                         f"dropped: {'; '.join(retired_rules)} (run `at init`, which removes them)"))
            missing_env = missing_seed_env(settings, seed_settings)
            if missing_env:
                findings.append(("WARN", f".claude/settings.json env does not set {', '.join(missing_env)} "
                                         "(run `at init`)"))

    import peer  # lib/peer.py, next to this file
    findings.extend(peer.doctor_findings(repo))  # nothing unless this checkout enabled peer checks
    import addons  # lib/addons.py, next to this file
    findings.extend(addons.doctor_findings(repo))  # nothing unless the repo enabled an add-on
    import model_policy  # lib/model_policy.py: policy parses, no global effort override, Codex models listed
    findings.extend(model_policy.doctor_findings(repo, extra_codex=[m for cli, m, _ in peer.configured(repo)
                                                                     if cli == "codex" and m]))

    import check  # lib/check.py: a code repo of .local/repos.map without a check list
    findings.extend(check.doctor_findings(repo))

    # a run that stops on an owner question tells the owner only through this command (see `at notify`)
    run_dirs = (repo / "docs" / "tasks_manager" / "_runs", repo / "docs" / "_plans" / "_runs")
    if any(any(path.glob("*/state.md")) for path in run_dirs) and not notify_command(repo):
        findings.append(("WARN", "owner notifications are off: set `git config agents.notifyCommand` "
                                 "or `AGENTS_NOTIFY_CMD`"))

    if (repo / "docs" / "tasks_manager").is_dir():
        _ledger_findings(repo, findings)
    if any((repo / "docs" / "resources").glob("*/design")):
        _design_findings(repo, findings)

    return findings


def _active_cached_plugin_root(harness: str, plugin: str, home: Path | None = None) -> Path | None:
    home = home or Path.home()
    versions = cached_plugins_for_harness(harness, home).get(plugin, [])
    if not versions:
        return None
    return home / f".{harness}" / "plugins" / "cache" / MARKETPLACE / plugin / versions[-1]


def _plugin_root_from_record(
    harness: str, plugin: str, record: dict, home: Path | None = None,
) -> Path | None:
    """Resolve the cache payload that corresponds to a harness inventory record."""
    home = home or Path.home()
    install_path = record.get("install_path")
    if install_path:
        return Path(str(install_path))
    installed_version = str(record.get("version", ""))
    if installed_version:
        return (
            home / f".{harness}" / "plugins" / "cache" / MARKETPLACE
            / plugin / installed_version
        )
    return _active_cached_plugin_root(harness, plugin, home)


def _cache_payload_missing(root: Path | None, harness: str, plugin: str) -> list[str]:
    """Return missing or unusable files from one installed plugin payload."""
    manifest = ".claude-plugin/plugin.json" if harness == "claude" else ".codex-plugin/plugin.json"
    required_files = [manifest]
    required_dirs = ["skills"]
    if plugin == "agents-core":
        required_files.extend(["bin/at", "lib/at.py", "seed/AGENTS.md"])
        required_files.append(
            "hooks/hooks.json" if harness == "claude" else "hooks/hooks.codex.json"
        )
        if harness == "codex":
            required_dirs.append("codex/agents")
    missing = [rel for rel in required_files if root is None or not (root / rel).is_file()]
    missing.extend(rel for rel in required_dirs if root is None or not (root / rel).is_dir())
    if root is not None and (root / "bin/at").is_file() and not os.access(root / "bin/at", os.X_OK):
        missing.append("bin/at (not executable)")
    return missing


def _runtime_findings(repo: Path, harness: str, strict: bool) -> list[tuple[str, str]]:
    """Machine/runtime checks. Advisory mode returns only actionable warnings."""
    findings: list[tuple[str, str]] = []
    issue = "ERROR" if strict else "WARN"
    if shutil.which(harness) is None:
        findings.append((issue, f"{harness} CLI is not on PATH"))
        return findings
    if strict:
        findings.append(("OK", f"{harness} CLI is on PATH"))

    inventory = cli_plugin_inventory(harness)
    if inventory is None:
        findings.append((issue, f"could not query the {harness} plugin inventory"))
        return findings
    core = inventory.get("agents-core")
    if core is None:
        findings.append((issue, f"agents-core@{MARKETPLACE} is not installed in {harness}"))
        return findings
    if not core.get("enabled"):
        findings.append((issue, f"agents-core@{MARKETPLACE} is disabled in {harness}"))
    elif strict:
        findings.append(("OK", f"agents-core@{MARKETPLACE} is installed and enabled in {harness}"))

    if harness == "codex":
        marketplaces = _run_json(["codex", "plugin", "marketplace", "list", "--json"])
        records = marketplaces.get("marketplaces", []) if isinstance(marketplaces, dict) else []
        configured = any(
            isinstance(record, dict) and record.get("name") == MARKETPLACE for record in records
        )
        if not configured:
            findings.append((issue, f"{MARKETPLACE} marketplace is not configured in Codex"))
        elif strict:
            findings.append(("OK", f"{MARKETPLACE} marketplace is configured in Codex"))

    cache_root = _plugin_root_from_record(harness, "agents-core", core)
    missing = _cache_payload_missing(cache_root, harness, "agents-core")
    if missing:
        findings.append((issue, f"{harness} agents-core cache is incomplete: {', '.join(missing)}"))
    elif strict:
        findings.append(("OK", f"{harness} agents-core cache payload is complete"))

    if shutil.which("jq") is None:
        findings.append((issue, f"jq is required by the {harness} agents-core hooks"))
    elif strict:
        findings.append(("OK", "jq is available for plugin hooks"))

    if harness == "claude":
        if shutil.which("node") is None:
            findings.append(("WARN", f"node is required by the {CAVEMAN_PLUGIN} hooks"))
        elif strict:
            findings.append(("OK", f"node is available for the {CAVEMAN_PLUGIN} hooks"))

    if harness == "codex":
        codex_skill = Path.home() / ".codex" / "skills" / CAVEMAN_SKILL / "SKILL.md"
        if codex_skill.is_file():
            if strict:
                findings.append(("OK", f"the {CAVEMAN_SKILL} companion skill is installed for Codex"))
        elif shutil.which("npx") is None:
            findings.append(("WARN", f"npx is required to install the {CAVEMAN_SKILL} companion skill "
                                     "for Codex (install Node, then `at update --codex`)"))
        else:
            findings.append(("WARN", f"the {CAVEMAN_SKILL} companion skill is not installed for Codex "
                                     f"({codex_skill}; run `at update --codex`)"))

        source = core_root() / "codex/agents"
        role_dir = source if repo == core_root().parents[1] else repo / ".codex/agents"
        findings.extend(_codex_role_findings(source, role_dir, issue, strict))
    return findings


def _codex_role_findings(source: Path, role_dir: Path, issue: str, strict: bool) -> list[tuple[str, str]]:
    """Compare on-disk role permissions while allowing customized prompts and descriptions."""
    roles = sorted(source.glob("*.toml"))
    if not roles:
        return [(issue, "Codex role source list is empty in agents-core")]
    findings = []
    try:
        import tomllib
    except ImportError:
        tomllib = None
        findings.append((issue, "checking Codex role sandbox declarations requires Python 3.11 or later"))
    for role in roles:
        path = role_dir / role.name
        if not path.is_file():
            findings.append((issue, f"Codex role file is missing: {path}"))
            continue
        if tomllib is None:
            continue
        try:
            expected = tomllib.loads(role.read_text())["sandbox_mode"]
            actual = tomllib.loads(path.read_text()).get("sandbox_mode")
        except (OSError, ValueError, KeyError) as exc:
            findings.append((issue, f"cannot check Codex role {path}: {exc}"))
            continue
        if actual != expected:
            findings.append((issue, f"{path}: expected sandbox_mode={expected!r}, found {actual!r}"))
    if strict and not findings:
        findings.append(("OK", f"all {len(roles)} Codex role files declare the expected sandbox_mode on disk"))
    return findings


def _print_doctor_findings(findings: list[tuple[str, str]]) -> int:

    for level, message in findings:
        print(f"{level:<5} {message}")
    errors = sum(1 for level, _ in findings if level == "ERROR")
    warns = sum(1 for level, _ in findings if level == "WARN")
    print(f"at doctor: {len(findings) - errors - warns} ok, {warns} warning(s), {errors} problem(s)")
    return 1 if errors else 0


def drift_items(repo: Path) -> list[str]:
    """What a seeded repo lacks compared with the installed plugin seed, as short phrases.

    The fast subset of `at doctor` behind `--drift`: no ledger check and no
    runtime check, so a session-start hook can afford it. Empty for a repo that
    is current, and for one that was never seeded (no routing table to compare).
    """
    agents_md = repo / "AGENTS.md"
    if not agents_md.is_file():
        return []
    text = agents_md.read_text()
    status, missing = seed_drift(text)
    if status in ("none", "unknown"):
        return []
    items = []
    if status == "behind":
        items.append(f"{len(missing)} routing row(s)")
    removed = [sid for sid in REMOVED_SKILL_IDS if f"`{sid}`" in text or f"/{sid}" in text or f"${sid}" in text]
    if removed:
        items.append(f"{len(removed)} removed skill id(s)")
    legacy = [name + "/" for name in ("_base", "playbooks") if (repo / name).is_dir()]
    if legacy:
        items.append(f"legacy {', '.join(legacy)}")
    try:
        seed_settings = json.loads((core_root() / "seed" / "settings.json").read_text())
        settings = json.loads((repo / ".claude" / "settings.json").read_text() or "{}")
    except (OSError, ValueError):
        return items
    if not isinstance(settings, dict):
        return items
    enabled = settings.get("enabledPlugins") or {}
    plugins = [key for key in sorted(seed_settings.get("enabledPlugins") or {}) if enabled.get(key) is not True]
    if plugins:
        items.append(f"{len(plugins)} seed plugin(s) not enabled")
    rules = missing_permission_rules(settings, seed_settings)
    if rules:
        items.append(f"{len(rules)} permission rule(s)")
    env = missing_seed_env(settings, seed_settings)
    if env:
        items.append(f"env {', '.join(env)}")
    return items


def installed_behind(home: Path) -> str | None:
    """One line when a harness cache of agents-core is older than the agents-template marketplace.

    File reads only, so the session-start hook can afford it. None when current, when the
    marketplace or a cache is absent, and on any read or parse error.
    """
    try:
        known = json.loads((home / ".claude" / "plugins" / "known_marketplaces.json").read_text())
        location = Path(known[MARKETPLACE]["installLocation"])
        manifest = location / "plugins" / "agents-core" / ".claude-plugin" / "plugin.json"
        latest = str(json.loads(manifest.read_text())["version"])
        behind = []
        for harness in ("claude", "codex"):
            versions = cached_plugins_for_harness(harness, home).get("agents-core", [])
            if versions and _version_key(versions[-1]) < _version_key(latest):
                behind.append(f"{harness} cache {versions[-1]} < {latest}")
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not behind:
        return None
    return (f"agents-template: installed plugins are behind the marketplace ({'; '.join(behind)}); "
            "run `at update`.")


def notify_command(repo: Path | None = None) -> list[str]:
    """The owner's notify command as argv: AGENTS_NOTIFY_CMD, else `git config agents.notifyCommand`.

    A blank value counts as unset, so a blank AGENTS_NOTIFY_CMD falls back to git config. The git config is read
    in `repo` (else the current directory). A value that does not split like a shell line is off: []. [] also
    means nothing is configured.
    """
    command = os.environ.get("AGENTS_NOTIFY_CMD", "").strip()
    if not command:
        done = _run_capture(["git", *(["-C", str(repo)] if repo else []), "config", "agents.notifyCommand"])
        command = done.stdout.strip() if done and done.returncode == 0 else ""
    try:
        return shlex.split(command)
    except ValueError:
        return []


def _claude_config_dir(home: Path) -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude")


def claude_install_records(home: Path) -> list[dict]:
    """Claude install records of every agents-template plugin: name, scope, projectPath, version.

    Reads $CLAUDE_CONFIG_DIR (else ~/.claude) installed_plugins.json; [] on any read or parse error.
    """
    try:
        plugins = json.loads((_claude_config_dir(home) / "plugins" / "installed_plugins.json").read_text())["plugins"]
        out = []
        for key, records in plugins.items():
            name, _, market = key.partition("@")
            if market != MARKETPLACE:
                continue
            for rec in records:
                if not isinstance(rec, dict):
                    continue
                path = rec.get("projectPath")
                out.append({"name": name, "scope": rec.get("scope"), "version": str(rec.get("version", "")),
                            "projectPath": path if isinstance(path, str) and path else None})
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def linked_worktree_main(path: Path) -> Path | None:
    """The main checkout when `path` is a linked git worktree, else None.

    A linked worktree's `.git` is a file `gitdir: <main>/.git/worktrees/<name>`. Claude Code loads plugins
    there through the main checkout's install record, so a project record kept at a worktree path is never
    read and never updated (`claude plugin update` run inside it answers for the main checkout).
    """
    try:
        text = (path / ".git").read_text()
    except (OSError, ValueError):
        return None
    if not text.startswith("gitdir:"):
        return None
    gitdir = Path(text[len("gitdir:"):].strip())
    if not gitdir.is_absolute():
        gitdir = (path / gitdir).resolve()
    if gitdir.parent.name != "worktrees":
        return None
    try:  # a linked worktree's gitdir names the shared git dir; a `--separate-git-dir` main checkout has none
        common = (gitdir / (gitdir / "commondir").read_text().strip()).resolve()
    except (OSError, ValueError):
        return None
    return common.parent


def install_record_behind(home: Path, repo: Path | None) -> list[str]:
    """One line per scope for the agents-template install records below the marketplace version.

    The user records and the project/local records at `repo` each get their own line, naming the plugins;
    records of other checkouts that still exist are summed in one line. A record at a linked worktree is
    skipped, since Claude Code reads the main checkout's record there. Nothing on any read or parse error.
    """
    try:
        known = json.loads((_claude_config_dir(home) / "plugins" / "known_marketplaces.json").read_text())
        root = Path(known[MARKETPLACE]["installLocation"])
        latest = str(json.loads((root / "plugins/agents-core/.claude-plugin/plugin.json").read_text())["version"])
        active, others = {}, []
        for rec in claude_install_records(home):
            if _version_key(rec["version"]) >= _version_key(latest):
                continue
            scope, tag = rec["scope"], f"{rec['name']} {rec['version']}"
            project = Path(rec["projectPath"]).resolve() if rec["projectPath"] else None
            if scope == "user":
                active.setdefault("user", []).append(tag)
            elif scope in ("project", "local") and project is not None and project.is_dir() \
                    and linked_worktree_main(project) is None:
                if project == repo:
                    active.setdefault(scope, []).append(tag)
                else:
                    others.append(f"{project} {tag}")
        lines = [f"WARN agents-template: active {scope} install record {', '.join(tags)} < {latest}; "
                 "run `at update`." for scope, tags in active.items()]
        if others:
            lines.append(f"WARN agents-template: {len(others)} other project install record(s) < {latest} "
                         f"({'; '.join(others)}); run `at update`.")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    return lines


def cmd_doctor_drift() -> int:
    """`at doctor --drift`: one line per drift (stale plugin cache, repo behind the seed). Always 0."""
    stale = installed_behind(Path.home())
    if stale:
        print(stale)
    repo = None
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=False)
        if out.returncode == 0 and out.stdout.strip():
            repo = Path(out.stdout.strip()).resolve()
    except (OSError, ValueError):
        pass
    for line in install_record_behind(Path.home(), repo):
        print(line)
    if repo is None:
        return 0
    try:
        items = drift_items(repo)
    except (OSError, ValueError):
        return 0
    if items:
        print(f"agents-template: this repo is behind the plugin seed ({'; '.join(items)}). "
              "Run `at doctor` for the detail and the agents-core:setup-project skill to adopt it.")
    return 0


def doctor_task_usage(repo: Path, taskid: str) -> int:
    import task_report

    if not task_report.ID_RE.fullmatch(taskid):
        print(f"at doctor: invalid task ID {taskid!r}", file=sys.stderr)
        return 2
    run = repo / task_report.TASKS / "_runs" / taskid
    state = run / "state.md"
    try:
        st = task_report.task_state(state, taskid)
        if st is None:
            task, archived, _ = task_report.find_task(repo, taskid)
            if task is None:
                raise task_report.ReportError(f"{taskid}: no task file or run state")
            status = "archived task" if archived else "task has no run state"
            print(f"{taskid}: dispatch usage unknown ({status}, no live receipts).")
            return 0
        lines = task_report.activity(run, with_usage=True, repo=repo, state=st)
    except (OSError, ValueError, IndexError, task_report.ReportError) as exc:
        print(f"at doctor: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(task_report.printable(line))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    if getattr(args, "context", False):
        if any(getattr(args, flag, False) for flag in ("drift", "claude", "codex", "all_harnesses")):
            print("at doctor: --context can only be combined with --usage TASK-ID", file=sys.stderr)
            return 2
        import context_doctor
        repo = repo_root()
        for line in context_doctor.lines(repo, _git_context_budget()):
            print(line)
        if args.usage is not None:
            return doctor_task_usage(repo, args.usage)
        print("Last observed compaction = unknown. Add --usage TASK-ID for receipt-linked observations.")
        return 0
    if getattr(args, "drift", False):
        if getattr(args, "usage", None) is not None:
            print("at doctor: select either --drift or --usage", file=sys.stderr)
            return 2
        return cmd_doctor_drift()
    repo = repo_root()
    if getattr(args, "usage", None) is not None:
        return doctor_task_usage(repo, args.usage)
    findings = _repo_doctor_findings(repo)
    import git_rules, grants
    ident = grants.repo_identity(grants._git(repo, "remote", "get-url", "--push", "origin") or "")
    broken = git_rules.load()[0] is None
    findings += [("ERROR" if broken else "OK", line) for line in git_rules.describe(ident)]
    stale = installed_behind(Path.home())
    if stale:
        findings.append(("WARN", stale))
    strict_harnesses = []
    if getattr(args, "all_harnesses", False):
        strict_harnesses = ["claude", "codex"]
    elif getattr(args, "claude", False):
        strict_harnesses = ["claude"]
    elif getattr(args, "codex", False):
        strict_harnesses = ["codex"]
    if strict_harnesses:
        for harness in strict_harnesses:
            findings.extend(_runtime_findings(repo, harness, strict=True))
    return _print_doctor_findings(findings)


# --------------------------------------------------------------------------- #
# at bootstrap
# --------------------------------------------------------------------------- #

def write_resolver(home: Path) -> Path:
    """Write the `at` resolver shim into <home>/.local/bin/at."""
    dst = home / ".local" / "bin" / "at"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(RESOLVER)
    dst.chmod(0o755)
    return dst


def _is_legacy_template_repo(path: Path) -> bool:
    """True if any ancestor of `path` looks like a pre-plugin template checkout."""
    for parent in [path, *path.parents]:
        if (parent / "_base").is_dir() or (parent / "playbooks").is_dir():
            return True
        if (parent / ".git").exists():
            break
    return False


def stale_skill_symlinks(home: Path) -> list[Path]:
    """Global skill symlinks that are dangling, or point into a legacy template skill tree.

    Two independent reasons a global skill symlink is stale:
      (a) its target no longer exists on disk at all -- e.g. the downstream
          repo it pointed into has already been `at migrate`d, which deletes
          its `_base/`/`playbooks/`/`skills/` dirs. Any dangling global skill
          symlink is worth reporting, regardless of what path it used to
          point to.
      (b) its target still exists but resolves into a repo that still has
          `_base/`/`playbooks/` -- the pre-migration case: a symlink into a
          legacy-layout repo that hasn't been migrated yet.
    """
    found: list[Path] = []
    for rel in (".claude/skills", ".codex/skills", ".agents/skills"):
        base = home / rel
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if not entry.is_symlink():
                continue
            target = Path(os.path.realpath(entry))
            if not target.exists():
                found.append(entry)
                continue
            text = str(target)
            if "/.claude/skills/" not in text and not re.search(r"/skills/[^/]+/", text):
                continue
            if _is_legacy_template_repo(target.parent):
                found.append(entry)
    return found


def _run(cmd: list[str], cwd: Path | None = None) -> bool:
    print("$ " + " ".join(cmd) + (f"   (in {cwd})" if cwd else ""))
    try:
        proc = subprocess.run(cmd, check=False, cwd=cwd)
    except FileNotFoundError:
        print(f"at: {cmd[0]} is not on PATH — skipped", file=sys.stderr)
        return False
    if proc.returncode != 0:
        print(f"at: command failed (exit {proc.returncode}) — continuing", file=sys.stderr)
        return False
    return True


def claude_plugin_installed(plugin_id: str) -> bool:
    """Whether `claude plugin list` reports `plugin_id` installed at user scope.

    Project-scoped rows (a `.claude/settings.json` elsewhere) do not count: the
    machine-level install is what bootstrap/update maintain.
    """
    data = _run_json(["claude", "plugin", "list", "--json"])
    if not isinstance(data, list):
        return False
    return any(
        isinstance(r, dict) and str(r.get("id", "")) == plugin_id
        and r.get("scope") in (None, "user")
        for r in data
    )


def companion_commands(harness: str, installed: bool = False) -> list[list[str]]:
    """Commands that install (or, when `installed`, refresh) the caveman companion."""
    if harness == "claude":
        if installed:
            return [["claude", "plugin", "marketplace", "update", CAVEMAN_MARKETPLACE],
                    ["claude", "plugin", "update", CAVEMAN_PLUGIN]]
        return [["claude", "plugin", "marketplace", "add", CAVEMAN_REPO],
                ["claude", "plugin", "install", CAVEMAN_PLUGIN]]
    if harness == "codex":
        # idempotent: re-adding refreshes the copy under ~/.codex/skills. `--yes` answers
        # npx's own "install skills?" prompt; the trailing `-y` is the skills CLI's.
        return [["npx", "--yes", SKILLS_CLI, "add", CAVEMAN_REPO, "--skill", CAVEMAN_SKILL,
                 "-g", "-a", "codex", "-y"]]
    raise ValueError(f"unknown harness: {harness}")


def _install_companions(harness: str) -> str:
    """Install or refresh the companion for `harness`.

    Returns 'installed', 'skipped' (tooling missing) or 'failed'. The companion is optional,
    so its outcome is reported but never fails bootstrap/update.
    """
    if harness == "codex" and shutil.which("npx") is None:
        print(f"at: npx is not on PATH — the {CAVEMAN_SKILL} skill for Codex was skipped "
              "(install Node, then re-run `at update --codex`)", file=sys.stderr)
        return "skipped"
    installed = harness == "claude" and claude_plugin_installed(CAVEMAN_PLUGIN)
    for command in companion_commands(harness, installed):
        if not _run(command):
            return "failed"
    return "installed"


def _print_companion_report(outcomes: dict[str, str]) -> None:
    for harness, status in outcomes.items():
        print(f"companion {CAVEMAN_PLUGIN} ({CAVEMAN_REPO}) for {harness}: {status}")


def detect_notifier() -> list[str]:
    """A notify command that reaches the owner on this host, as argv, or [].

    A paired Moshi (`moshi-hook status` says paired) pushes to the owner's phone, also from a headless host reached
    over SSH. `notify-send` counts only with a graphical session (DISPLAY or WAYLAND_DISPLAY): without one no
    notification service shows it. `at notify` appends the title as the last argument and pipes the body on stdin.
    """
    local = Path.home() / ".local" / "bin" / "moshi-hook"
    hook = shutil.which("moshi-hook") or (str(local) if os.access(local, os.X_OK) else None)
    if hook:
        done = _run_capture([hook, "status"])
        if done and done.returncode == 0 and re.search(r"^status:\s*paired\b", done.stdout, re.M):
            return [hook, "notify", "--source", "agents-template", "--strict", "--title"]
    send = shutil.which("notify-send")
    if send and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return [send]
    return []


def setup_notify() -> None:
    """Set `git config --global agents.notifyCommand` to a detected notifier when no command is configured."""
    if os.environ.get("AGENTS_NOTIFY_CMD", "").strip():
        return
    done = _run_capture(["git", "config", "--global", "agents.notifyCommand"])
    if done and done.returncode == 0 and done.stdout.strip():
        return
    found = detect_notifier()
    if not found:
        print("owner notifications: off, no notifier found on this host (a paired Moshi, or notify-send with a "
              "desktop). Set one: `git config --global agents.notifyCommand '<command>'`; `at notify` appends the "
              "title as the last argument and pipes the body on stdin.")
        return
    command = shlex.join(found)
    done = _run_capture(["git", "config", "--global", "agents.notifyCommand", command])
    if done and done.returncode == 0:
        print(f"owner notifications: set `git config --global agents.notifyCommand {shlex.quote(command)}`")
    else:
        print(f"owner notifications: could not set the git config; run `git config --global agents.notifyCommand "
              f"{shlex.quote(command)}`", file=sys.stderr)


def cmd_bootstrap(args: argparse.Namespace) -> int:
    source = str(Path(args.local).expanduser().resolve()) if args.local else DEFAULT_SOURCE
    want_claude, want_codex = args.claude, args.codex
    if not want_claude and not want_codex:
        want_claude = want_codex = True

    names = ["agents-core"]
    for flag, name in ((args.tasks, "agents-tasks"), (args.extras, "agents-extras"),
                       (args.personal, "agents-personal")):
        if flag:
            names.append(name)

    failures = 0
    companions: dict[str, str] = {}
    if want_claude:
        failures += not _run(["claude", "plugin", "marketplace", "add", source])
        for name in names:
            failures += not _run(["claude", "plugin", "install", f"{name}@{MARKETPLACE}"])
        companions["claude"] = _install_companions("claude")
        failures += install_user_rules("claude")
    if want_codex:
        failures += not _run(["codex", "plugin", "marketplace", "add", source])
        for name in names:
            failures += not _run(["codex", "plugin", "add", f"{name}@{MARKETPLACE}"])
        companions["codex"] = _install_companions("codex")
        failures += install_user_rules("codex")

    resolver = write_resolver(Path.home())
    print(f"wrote {resolver} (make sure ~/.local/bin is on PATH)")
    setup_notify()

    if args.clean_global_skills:
        candidates = stale_skill_symlinks(Path.home())
        if not candidates:
            print("no stale global skill symlinks found")
        else:
            print("stale global skill symlinks (dangling, or resolving into a legacy template tree):")
            for link in candidates:
                print(f"  {link} -> {os.path.realpath(link)}")
            if args.yes:
                for link in candidates:
                    link.unlink()
                print(f"removed {len(candidates)} symlink(s)")
            else:
                print("re-run with --yes to remove them")

    print()
    _print_companion_report(companions)
    print("Other third-party plugins are installed from their own marketplaces the same way, e.g.:")
    print("  claude plugin marketplace add obra/superpowers-marketplace")
    print("  claude plugin install superpowers@superpowers-marketplace")
    return 1 if failures else 0


# --------------------------------------------------------------------------- #
# at update
# --------------------------------------------------------------------------- #

def installed_plugins(home: Path | None = None) -> dict[str, dict[str, list[str]]]:
    """Cached agents-template plugins, kept separate by harness."""
    return {
        harness: cached_plugins_for_harness(harness, home)
        for harness in ("claude", "codex")
    }


def _command_supported(cmd: list[str]) -> bool:
    proc = _run_capture([*cmd, "--help"])
    return proc is not None and proc.returncode == 0


def codex_update_commands(
    plugin_names: list[str], source_type: str,
    supports=None,
) -> list[list[str]]:
    """Build the supported Codex refresh/reinstall command sequence."""
    supports = supports or _command_supported
    commands: list[list[str]] = []
    if source_type == "git":
        upgrade = ["codex", "plugin", "marketplace", "upgrade", MARKETPLACE]
        legacy_update = ["codex", "plugin", "marketplace", "update", MARKETPLACE]
        if supports(upgrade[:-1]):
            commands.append(upgrade)
        elif supports(legacy_update[:-1]):
            commands.append(legacy_update)
        else:
            raise ValueError("Codex supports neither marketplace upgrade nor marketplace update")
    elif source_type != "local":
        raise ValueError(f"unsupported Codex marketplace source type: {source_type or 'unknown'}")
    commands.extend(
        ["codex", "plugin", "add", f"{name}@{MARKETPLACE}"] for name in plugin_names
    )
    return commands


def codex_marketplace_source_type() -> str | None:
    data = _run_json(["codex", "plugin", "marketplace", "list", "--json"])
    records = data.get("marketplaces", []) if isinstance(data, dict) else []
    for record in records:
        if not isinstance(record, dict) or record.get("name") != MARKETPLACE:
            continue
        source = record.get("marketplaceSource")
        if isinstance(source, dict):
            source_type = source.get("sourceType")
            return str(source_type) if source_type else None
    return None


def _verify_codex_cache(plugin_names: list[str]) -> list[str]:
    """Return verification problems after a Codex reinstall."""
    problems = []
    inventory = cli_plugin_inventory("codex")
    if inventory is None:
        return ["could not query the Codex plugin inventory"]
    for name in plugin_names:
        record = inventory.get(name)
        if record is None or not record.get("installed") or not record.get("enabled"):
            problems.append(f"{name}: Codex does not report it installed and enabled")
            continue
        root = _plugin_root_from_record("codex", name, record)
        missing = _cache_payload_missing(root, "codex", name)
        if missing:
            problems.append(f"{name}: cache missing {', '.join(missing)}")
    return problems


def _update_claude_records(names: list[str]) -> int:
    """Update each plugin at every Claude install record; return the number of failed commands.

    `claude plugin update` without a scope touches one record only (the current project's, else the user's),
    so the other project records keep old versions and those checkouts load old skills and an old `at`.
    Each project or local record whose path exists is updated from that path with its own `--scope`; a record whose
    path is gone is reported and left alone, and one at a linked worktree is skipped and reported: Claude
    Code reads the main checkout's record there, and the update run inside the worktree is a no-op. A plugin
    with no record keeps the plain call.
    """
    records = claude_install_records(Path.home())
    failures, gone, worktrees = 0, set(), set()
    for name in names:
        mine = [rec for rec in records if rec["name"] == name]
        if not mine:
            failures += not _run(["claude", "plugin", "update", f"{name}@{MARKETPLACE}"])
            continue
        if any(rec["scope"] == "user" for rec in mine):
            failures += not _run(["claude", "plugin", "update", f"{name}@{MARKETPLACE}", "--scope", "user"],
                                 cwd=Path.home())
        for rec in mine:
            if rec["scope"] not in ("project", "local") or not rec["projectPath"]:
                continue
            path = Path(rec["projectPath"])
            if not path.is_dir():
                gone.add(str(path))
                continue
            if linked_worktree_main(path) is not None:
                worktrees.add(str(path))
                continue
            failures += not _run(["claude", "plugin", "update", f"{name}@{MARKETPLACE}", "--scope", rec["scope"]],
                                 cwd=path)
    for path in sorted(gone):
        print(f"at update: skipped a project install record whose checkout is gone: {path}")
    for path in sorted(worktrees):
        print(f"at update: skipped a project install record at a linked worktree (its main checkout's record "
              f"applies there): {path}")
    return failures


def cmd_update(args: argparse.Namespace) -> int:
    """Refresh the marketplace and update every installed plugin from it."""
    cached = installed_plugins()
    reported = {
        harness: cli_plugin_inventory(harness) if shutil.which(harness) else None
        for harness in ("claude", "codex")
    }
    names = {
        harness: sorted(
            reported[harness] if reported[harness] is not None else cached[harness]
        )
        for harness in ("claude", "codex")
    }
    if not any(names.values()):
        print(f"at update: no {MARKETPLACE} plugins are installed on this machine.")
        print("Install them first: at bootstrap")
        return 1

    running = version()
    print(f"agents-core shipping this `at`: {running}")
    for harness in ("claude", "codex"):
        if not names[harness]:
            continue
        print(f"  {harness}:")
        for name in names[harness]:
            versions = cached[harness].get(name, [])
            live_inventory = reported[harness] or {}
            reported_version = str(live_inventory.get(name, {}).get("version", ""))
            display_version = reported_version or (versions[-1] if versions else "?")
            other_versions = [item for item in versions if item != display_version]
            extra = (
                f"  (also cached: {', '.join(other_versions)})"
                if other_versions else ""
            )
            print(f"    {name:<16} {display_version}{extra}")

    if args.check:
        print("\nat update --check: read-only. Run `at update` to refresh the marketplace and "
              "update these plugins, then restart the CLI to load them.")
        print("For the repo side: `at doctor` reports routing-table drift; "
              "agents-core:setup-project adopts it.")
        return 0

    want_claude, want_codex = args.claude, args.codex
    if not want_claude and not want_codex:
        want_claude = bool(names["claude"] and shutil.which("claude"))
        want_codex = bool(names["codex"] and shutil.which("codex"))
    selected = [
        harness for harness, wanted in (("claude", want_claude), ("codex", want_codex)) if wanted
    ]
    if not selected:
        print("at update: cached plugins exist, but no configured harness CLI is available.", file=sys.stderr)
        return 1

    failures = 0
    companions: dict[str, str] = {}
    if want_claude:
        if shutil.which("claude") is None or not names["claude"]:
            print("at update: --claude requested, but no Claude agents-template installation was found.",
                  file=sys.stderr)
            failures += 1
        else:
            failures += not _run(["claude", "plugin", "marketplace", "update", MARKETPLACE])
            failures += _update_claude_records(names["claude"])
            companions["claude"] = _install_companions("claude")
            failures += install_user_rules("claude")
    if want_codex:
        if shutil.which("codex") is None or not names["codex"]:
            print("at update: --codex requested, but no Codex agents-template installation was found.",
                  file=sys.stderr)
            failures += 1
        else:
            source_types = {
                str(record.get("source_type")) for record in (reported["codex"] or {}).values()
                if record.get("source_type")
            }
            if not source_types:
                fallback_source_type = codex_marketplace_source_type()
                if fallback_source_type:
                    source_types.add(fallback_source_type)
            if len(source_types) != 1:
                print("at update: could not determine one Codex marketplace source type.", file=sys.stderr)
                failures += 1
            else:
                try:
                    commands = codex_update_commands(names["codex"], source_types.pop())
                except ValueError as exc:
                    print(f"at update: {exc}", file=sys.stderr)
                    failures += 1
                else:
                    codex_failed = False
                    for command in commands:
                        if not _run(command):
                            failures += 1
                            codex_failed = True
                            break
                    if not codex_failed:
                        problems = _verify_codex_cache(names["codex"])
                        for problem in problems:
                            print(f"at update: Codex verification failed: {problem}", file=sys.stderr)
                        failures += len(problems)
                        companions["codex"] = _install_companions("codex")
                        failures += install_user_rules("codex")

    setup_notify()
    print()
    _print_companion_report(companions)
    print("Restart the CLI to load the updated plugins — a running session keeps the old ones.")
    print("Then, in each downstream repo: `at doctor` reports routing-table drift, and "
          "agents-core:setup-project adopts it.")
    return 1 if failures else 0


# --------------------------------------------------------------------------- #
# agents-tasks script wrappers
# --------------------------------------------------------------------------- #

def _run_tasks_script(name: str, extra: list[str]) -> int:
    script = tasks_root() / "skills" / "task-ledger" / "scripts" / name
    if not script.exists():
        die(f"{script} is missing from the installed agents-tasks plugin")
    runner = [sys.executable] if name.endswith(".py") else ["bash"]
    cmd = runner + [str(script), "--root", str(repo_root())] + extra
    return subprocess.run(cmd, check=False, env={**os.environ, "AT_CORE_LIB": str(core_root() / "lib")}).returncode


def cmd_design(args: argparse.Namespace) -> int:
    script = tasks_root() / "skills" / "knowledge-base" / "scripts" / "design_tree.py"
    if not script.exists():
        die(f"{script} is missing from the installed agents-tasks plugin")
    cmd = [sys.executable, str(script), "--root", str(repo_root())] + {"check": ["--check"], "stale": ["--stale"]}.get(args.action, [])
    return subprocess.run(cmd, check=False).returncode


def cmd_explore(args: argparse.Namespace) -> int:
    script = tasks_root() / "skills" / "exploratory-test" / "scripts" / "explore.py"
    if not script.exists():
        die(f"{script} is missing from the installed agents-tasks plugin")
    return subprocess.run([sys.executable, str(script), "--root", str(repo_root())]
                          + (["--dir", args.dir] if args.dir else []) + args.rest, check=False).returncode


def cmd_ledger(args: argparse.Namespace) -> int:
    if args.action != "rotate-log" and args.all:
        die("usage: `--all` belongs to `at ledger rotate-log`", code=2)
    if args.action == "sync":
        extra: list[str] = []
    elif args.action == "check":
        extra = ["--check"]
    else:  # rotate-log
        if bool(args.task_id) == bool(args.all):
            die("usage: at ledger rotate-log <TASK_ID> | at ledger rotate-log --all", code=2)
        extra = ["rotate-log", args.task_id or "--all"]
    code = _run_tasks_script("sync_todo_ledgers.py", extra)
    # Task `Spec refs` feed the design indexes, so the ledger commands carry the design trees along.
    if args.action in ("sync", "check") and any((repo_root() / "docs" / "resources").glob("*/design")):
        code = max(code, cmd_design(args))
    return code


def cmd_reserve(args: argparse.Namespace) -> int:
    if not args.rest:
        die("usage: at reserve inbox <slug> | at reserve task <PREFIX> <TYPE> <slug>", code=2)
    return _run_tasks_script("reserve_work_item.sh", list(args.rest))


def cmd_lease(args: argparse.Namespace) -> int:
    import lease  # lib/lease.py, next to this file
    return lease.main(list(args.rest))


def cmd_check(args: argparse.Namespace) -> int:
    import check  # lib/check.py, next to this file
    rest = (["--base", args.base] if args.base else []) + ["--skip-commands"] * args.skip_commands + ["--json"] * args.json
    rest += [f"--{name}-hook" for name in ("install", "uninstall", "print") if getattr(args, f"{name}_hook")]
    return check.main(rest, Path.cwd())


def cmd_worktrees(args: argparse.Namespace) -> int:
    import worktrees  # lib/worktrees.py, next to this file
    return worktrees.main((["prune"] if args.action == "prune" else []) + ["--yes"] * args.yes, Path.cwd())


def cmd_sessions(args: argparse.Namespace) -> int:
    import sessions  # lib/sessions.py, next to this file
    return sessions.main(["--notice"] * args.notice, Path.cwd(), run_guard_dir())


def cmd_job(args: argparse.Namespace) -> int:
    import job  # lib/job.py, next to this file
    return job.main(list(args.rest))


def cmd_wait(args: argparse.Namespace) -> int:
    import job
    return job.wait_file(args.file, args.match, args.fail, args.timeout)


def cmd_task(args: argparse.Namespace) -> int:
    if not args.rest:
        die("usage: at task brief <TASK_ID> --phase N | at task brief --check FILE | at task restore <TASK_ID> | at task run-state init|check|show|set <TASK_ID> | at task log <TASK_ID> TEXT | at task tick <TASK_ID> --phase N|--acceptance | at task phase start|package|verdicts|commit <TASK_ID> N | at task run <TASK_ID>... | at task size <TASK_ID> --phase N|--final | at task status [<ID>...|--all]", code=2)
    if args.rest[0] == "native-usage":
        import task_native_usage
        return task_native_usage.main(args.rest[1:], repo_root())
    if args.rest[0] == "objective":
        import task_objective
        return task_objective.main(args.rest[1:], repo_root())
    if args.rest[0] == "run":
        import task_run  # lib/task_run.py, next to this file
        scripts = tasks_root() / "skills" / "task-ledger" / "scripts"
        return task_run.main(list(args.rest[1:]), repo_root(), core_root(), scripts)
    if args.rest[0] == "phase":
        import task_phase  # lib/task_phase.py: one phase of `at task run`, a step per command; needs agents-tasks
        scripts = tasks_root() / "skills" / "task-ledger" / "scripts"
        return task_phase.main(list(args.rest[1:]), repo_root(), core_root(), scripts)
    if args.rest[0] == "size":
        import task_size  # lib/task_size.py, next to this file
        return task_size.main(list(args.rest[1:]), repo_root())
    if args.rest[0] == "archive-evidence":
        import task_report
        if len(args.rest) != 2 or not task_report.ID_RE.fullmatch(args.rest[1]):
            die("usage: at task archive-evidence TASK-ID", code=2)
        if tasks := find_tasks_root():
            sys.path.append(str(tasks / "skills" / "task-ledger" / "scripts"))
        try:
            task_report.archive_evidence(repo_root(), args.rest[1])
        except (OSError, ValueError, task_report.ReportError) as exc:
            die(str(exc), code=2)
        return 0
    if args.rest[0] == "report":
        import task_report  # lib/task_report.py, next to this file
        return task_report.main(list(args.rest[1:]), repo_root())
    if args.rest[0] == "status":
        import task_report  # lib/task_report.py, next to this file
        if tasks := find_tasks_root():
            sys.path.append(str(tasks / "skills" / "task-ledger" / "scripts"))
        repo = Path.cwd() if "--all" in args.rest else repo_root()  # --all reads the whole machine, from anywhere
        return task_report.status_main(list(args.rest[1:]), repo, run_guard_dir())
    if args.rest[0] == "handoff":
        scripts = tasks_root() / "skills" / "task-ledger" / "scripts"
        sys.path.insert(0, str(scripts))
        import maintenance_handoff
        return maintenance_handoff.main(list(args.rest[1:]))
    return _run_tasks_script("task_brief.py", list(args.rest))


def run_guard_dir() -> Path:
    base = os.environ.get("AGENTS_RUN_GUARD_DIR")
    if base:
        return Path(base)
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "agents-template" / "run-guard"


def _run_guard_clear(marker: Path, everything: bool = False, keep_watch: bool = False) -> None:
    """Remove a marker's side files (.status, .count, .ctx, .watch, .sent/), and the marker, the watch record and the
    watcher's log when `everything`. `keep_watch` leaves the `.watch` of a live watcher in place."""
    suffixes = (".status", ".count", ".sent", ".ctx") + (() if keep_watch else (".watch",)) + \
        ((".watch.log", ".watch.state") if everything else ())
    sides = [marker.with_name(marker.name + s) for s in suffixes]
    temps = (".status.",) + ((".watch.state.", ".arm.") if everything else ())
    for temp in temps:  # temp files (`<name>.<pid>`) of an interrupted write
        sides += [p for p in marker.parent.glob(marker.name + temp + "*") if p.name[len(marker.name + temp):].isdigit()]
    for side in sides:
        shutil.rmtree(side, ignore_errors=True) if side.is_dir() and not side.is_symlink() else side.unlink(missing_ok=True)
    if everything:
        marker.unlink(missing_ok=True)


def _git_context_budget() -> str:
    """Read one short setting, keeping an oversized override distinct from an absent one."""
    import select
    try:
        proc = subprocess.Popen(["git", "config", "agents.contextBudget"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    except FileNotFoundError:
        return ""
    # Allow surrounding whitespace and git's newline. Never collect the entire value or echo it.
    limit = 128
    deadline = time.monotonic() + 15
    with proc, proc.stdout:
        data = bytearray()
        try:
            while len(data) <= limit:
                timeout = max(0, deadline - time.monotonic())
                if not select.select([proc.stdout], [], [], timeout)[0]:
                    return ""
                chunk = proc.stdout.read(limit + 1 - len(data))
                if not chunk:
                    status = proc.wait(timeout=max(0, deadline - time.monotonic()))
                    return data.decode(errors="replace").strip() if status == 0 else ""
                data.extend(chunk)
            return "oversized"
        except subprocess.TimeoutExpired:
            return ""
        finally:
            if proc.poll() is None:
                proc.kill()


def _guard_windows():
    from context_doctor import CLAUDE_FILES, settings
    root = _run_capture(["git", "rev-parse", "--show-toplevel"])
    if root and root.returncode == 0:
        checkout_settings = Path(root.stdout.strip()) / ".claude"
        for name in CLAUDE_FILES:
            config = settings(checkout_settings / name, json.loads)
            if config is not None:
                yield name, config.get("autoCompactWindow")


_MARKER_LINE = re.compile(r"task\t[^\t]+\t[^\t]+|state\t.+|meta\t[a-z]+\t.*")


def marker_wellformed(text: str) -> bool:
    """The format `run-guard arm` writes: not empty, every line a task, state or meta line, no CR or NUL; bytes are
    not decoded (the caller passes latin-1 text), as the hook reads them under LC_ALL=C. Mirrors
    marker_wellformed in hooks/lib/run-open.sh, which the coordinator fence and the Stop hook use; keep the two equal."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return bool(lines) and "\r" not in text and "\0" not in text and all(_MARKER_LINE.fullmatch(x) for x in lines)


def _run_guard_context(marker: Path, rest: list[str], usage: str) -> int:
    """`at run-guard context --transcript F` (hooks/context-guard.sh): exit 1 with the context on stdout only when the
    session is armed (a marker that is not DONE), not supervised (the supervisor has its own budget) and its context
    is past `git config agents.contextBudget` (default CONTEXT_BUDGET, 0 = off). Without an explicit budget,
    a positive integer repo autoCompactWindow disables the budget, except for a Claude --coordinator marker (COORDINATOR_BUDGET)."""
    if len(rest) != 2 or rest[0] != "--transcript":
        die(usage, code=2)
    import task_report  # lib/task_report.py, next to this file
    stop = task_report.marker_stop(marker)
    if os.environ.get("AGENTS_SUPERVISOR") or not marker.is_file() or (stop and stop[1] == "DONE"):
        return 0
    from context_doctor import guard_budget
    budget, _ = guard_budget(_git_context_budget(), _guard_windows(), 'meta\tcoordinator\ton' in marker.read_text('latin-1').split('\n') and not os.environ.get('AGENTS_CODEX'))
    import sup_digest  # lib/sup_digest.py, next to this file: the transcript tail reader
    ctx = sup_digest.last_context(rest[1]) if budget > 0 else None
    if ctx is None or ctx <= budget:
        return 0
    print(ctx)
    return 1


def cmd_context(args: argparse.Namespace) -> int:
    import context_profile  # lib/context_profile.py, next to this file
    return context_profile.main(args.transcript, args.session, args.segments, args.detail)


def cmd_run_guard(args: argparse.Namespace) -> int:
    """Arm, show or drop the Stop-hook marker of this session (hooks/run-guard.sh reads it)."""
    usage = ("usage: at run-guard arm [--coordinator] [--watch [--allow-bypass] [--budget-usd N] [--max-resumes N] [--interval S] "
             "[--until HH:MM] [--idle MIN] [--pause S]] <TASK_ID|path/to/state.md>... | status [--line] | disarm | watch [caps] "
             "| context --transcript F | plan-receipt [--expect-commit] <state.md>"
             "  [--session ID]")
    rest = list(args.rest)
    from lease import session_id, session_source
    session, source = session_id(), session_source()
    if "--session" in rest:
        i = rest.index("--session")
        if i + 1 >= len(rest):
            die(usage, code=2)
        session = rest[i + 1]
        del rest[i:i + 2]
    if len(rest) > 1 and rest[0] == "disarm":
        disarm_usage = "usage: at run-guard disarm [--session ID]"
        if len(rest) == 2 and rest[1] in ("-h", "--help"):
            print(disarm_usage)
            return 0
        die(disarm_usage, code=2)
    if rest and rest[0] == "plan-receipt":
        expect_commit = "--expect-commit" in rest
        if expect_commit:
            rest.remove("--expect-commit")
        if len(rest) != 2:
            die(usage, code=2)
        from plan_receipt import receipt
        try:
            print(receipt(Path(rest[1]), expect_commit))
        except (OSError, ValueError) as err:
            die(f"run-guard: {err}", code=2)
        return 0
    if not rest or rest[0] not in ("arm", "status", "disarm", "watch", "context"):
        die(usage, code=2)
    import run_watch  # lib/run_watch.py, next to this file: the watchdog
    if not run_watch.ID_RE.fullmatch(session or ""):
        if rest[0] == "status" and "--line" in rest:
            return 0  # the status line asks quietly
        print("at: run-guard: this harness exposes no session id (CLAUDE_CODE_SESSION_ID or CODEX_SESSION_ID). "
              "Keep this turn open, wait for workers, collect their results and advance every runnable task.",
              file=sys.stderr)
        return 3
    marker = run_guard_dir() / session
    if rest[0] == "context":
        return _run_guard_context(marker, rest[1:], usage)
    if rest[0] == "watch":  # the watchdog itself, in the foreground; `arm --watch` starts it detached
        return run_watch.main(marker, rest[1:], core_root() / "bin" / "at")
    if rest[0] == "disarm":
        run_watch.stop_watcher(marker)  # only a pid whose argv is this session's watcher is signalled
        _run_guard_clear(marker, everything=True)
        print("run-guard: off for this session")
        return 0
    # split on \n only: Python's splitlines() also breaks on U+2028 and friends, which a session could plant
    lines = [x for x in marker.read_text(errors="replace").split("\n") if x] if marker.is_file() else []
    import task_report  # lib/task_report.py, next to this file: the marker and its side files are session-writable
    printable = task_report.printable
    if rest[0] == "status" and "--line" in rest:  # one short line for statusline.sh, or nothing
        stop = task_report.marker_stop(marker)
        ids = task_report.marker_ids([x.split("\t") for x in lines])
        if ids and not (stop and stop[1] == "DONE"):
            print(printable(f"run {' '.join(ids)}") + (f" · {stop[1]} {stop[2][:60]}".rstrip() if stop and stop[1] else ""))
        return 0
    if rest[0] == "status":
        if not lines:
            print("run-guard: off for this session")
        for line in lines:
            print("run-guard: " + printable(line.replace("\t", " ")))
        status = marker.with_name(marker.name + ".status")
        if status.is_file():
            print("run-guard: status " + printable(" | ".join(x for x in status.read_text(errors="replace").split("\n") if x)))
        count, sent, watch = (marker.with_name(marker.name + x) for x in (".count", ".sent", ".watch"))
        if count.is_file():
            print("run-guard: sent back " + printable(count.read_text(errors="replace").strip().split(" ")[0][:10]) + " time(s) in a row")
        if sent.is_dir():
            print("run-guard: notified " + printable(", ".join(sorted(e.name for e in sent.iterdir())) or "nothing"))
        if watch.exists():
            pid = run_watch.watcher_pid(marker)
            print(f"run-guard: watcher pid {pid} is running (log: {marker.name}.watch.log)" if pid
                  else "run-guard: a watcher file is left, but no watcher runs")
        rec = run_watch.load_record(marker)
        if rec is not None:
            print(f"run-guard: watch record: {rec.get('used', '?')} of {rec.get('max_resumes', '?')} restarts used, "
                  f"budget {rec.get('budget_usd', '?')} USD" if rec else "run-guard: watch record is damaged")
        import grants  # lib/grants.py: the owner grants in force for this repo, each with its owner line
        for line in grants.status_lines(Path.cwd()):
            print("run-guard: " + printable(line))
        return 0
    caps, rest = run_watch.parse_caps(rest, partial=True)  # a bad cap is a usage error before anything is written
    want_watch = "--watch" in rest
    last_stop = task_report.marker_stop(marker)
    # An existing marker that is empty or malformed is what the fence reads as a coordinator (fail closed), so a re-arm
    # keeps it ON; a well-formed one keeps the line it has, unless the run is DONE.
    existing = marker.read_bytes().decode("latin-1") if marker.is_file() else None  # bytes as they are: no CRLF or UTF-8 repair
    coordinator = "--coordinator" in rest or (existing is not None and (
        not marker_wellformed(existing) or ("meta\tcoordinator\ton" in lines and not (last_stop and last_stop[1] == "DONE"))))
    rest = [x for x in rest if x not in ("--watch", "--coordinator")]
    if (caps and not want_watch) or len(rest) < 2:
        die(usage, code=2)
    if want_watch and source == "codex":
        die("run-guard: the watchdog restarts only Claude sessions; arm without --watch", code=2)
    if want_watch and not shutil.which("cksum"):  # the watcher's event keys need it; without it no tick works
        die("run-guard: no `cksum` on PATH, so the watcher cannot run; arm without --watch", code=2)
    if want_watch and run_watch.watcher_pid(marker) is None:  # the watcher would refuse at start: say why here
        rec = run_watch.open_record(marker, caps)
        if not run_watch.restart_caps_ok(rec):
            die(f"run-guard: less than 0.01 USD per restart ({rec['budget_usd']} USD over {rec['max_resumes']} "
                "restarts, the lower of these flags and the watch record); nothing was armed", code=2)
    for target in rest[1:]:
        if Path(target).is_file():
            line = f"state\t{Path(target).resolve()}"
        else:
            root = repo_root()
            if not list((root / "docs" / "tasks_manager" / "_todos").glob(f"{target}-*.md")):
                die(f"run-guard: {target} is neither a file nor an open task in docs/tasks_manager/_todos/")
            line = f"task\t{root}\t{target}"
        if line not in lines:
            lines.append(line)
    marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    marker.parent.chmod(0o700)  # mkdir's mode does not tighten a directory that already exists
    cutoff = time.time() - 14 * 86400
    for old in marker.parent.iterdir():  # markers and side files of sessions that are long gone
        try:
            if old.lstat().st_mtime >= cutoff:
                continue
            if old.is_dir() and not old.is_symlink():
                if old.name.endswith(".sent"):  # only this tool's own directory, never someone else's
                    shutil.rmtree(old, ignore_errors=True)
            else:
                old.unlink(missing_ok=True)
        except OSError:
            pass  # a prune must never stop `arm`
    # any re-arm keeps a live watcher as it is; `--watch` replaces a dead one, which continues from the record
    keep = run_watch.watcher_pid(marker) is not None
    _run_guard_clear(marker, keep_watch=keep)  # a new arm starts clean: no DONE status, no count, no sent events
    now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    pid = run_watch.to_pid(os.environ.get("CLAUDE_PID", ""))
    meta = [f"meta\tpid\t{pid}"] if pid else []
    meta += [f"meta\tcwd\t{Path.cwd()}", f"meta\tarmed\t{now}"]
    if coordinator:
        meta.append("meta\tcoordinator\ton")
    meta += ([x for x in lines if x.startswith("meta\twatch\t")][:1] if keep else
             [f"meta\twatch\ton {' '.join(run_watch.flags_of(caps))}".rstrip()] if want_watch else [])
    lines = [x for x in lines if not x.startswith("meta\t")] + meta
    tmp = marker.with_name(f"{marker.name}.arm.{os.getpid()}")  # temp + rename: a reader never sees half a marker
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write("\n".join(lines) + "\n")
    os.replace(tmp, marker)
    if source == "codex" and not os.environ.get("AGENTS_SUPERVISOR"):
        waiting = "wait for workers inside this turn; report `Run: BLOCKED owner-only: <item> | reply: <words>` only when no target can advance"
    else:
        job = "<job>"
        if coordinator and not os.environ.get("AGENTS_SUPERVISOR"):
            job = "<live task or timer ID> <optional description>"
        waiting = f"the turn ends only on `Run: WAITING {job}` or `Run: BLOCKED owner-only: <item> | reply: <words>` until they are done"
    print(f"run-guard: armed for this session ({len(lines) - len(meta)} target(s)); {waiting}")
    import repo_reach  # lib/repo_reach.py: a required sibling repo the task does not mention
    for target in (x.split("\t") for x in lines if x.startswith("task\t")):
        for path in list((Path(target[1]) / "docs" / "tasks_manager" / "_todos").glob(f"{target[2]}-*.md"))[:1]:
            missing = repo_reach.gaps(Path(target[1]), path.read_text(encoding="utf-8", errors="replace"))
            if missing:
                print("run-guard: " + printable(repo_reach.message(target[2], missing)))
    import peer  # lib/peer.py, next to this file
    peer_note = [t for level, t in peer.doctor_findings(repo_root()) if level != "OK"] or (
        [] if peer.configured(repo_root()) else ["peer checks: not enabled"])
    if peer_note:
        print("run-guard: " + printable(peer_note[0]))
    # without a command every WAITING, BLOCKED, HANDOFF and DONE notice of this run reaches nobody; a supervised
    # worker is told by its supervisor, so it gets no warning
    if not os.environ.get("AGENTS_SUPERVISOR") and not notify_command(repo_root()):
        print("run-guard: owner notifications are off: a stop on an owner question reaches nobody; set "
              "`git config agents.notifyCommand '<command>'` (or AGENTS_NOTIFY_CMD)")
    elif not os.environ.get("AGENTS_SUPERVISOR") and not notify_chat_on(session):
        print("run-guard: owner notices are off in this chat; the owner turns them on with agents-core:notify "
              "or `at notify on`")
    if not want_watch:
        return 0
    if "pid" not in {x.split("\t")[1] for x in meta}:
        print("run-guard: no session pid (CLAUDE_PID): the watcher can notify, but never restarts", file=sys.stderr)
    if not any(x.startswith("task\t") for x in lines):
        print("run-guard: no task target: the watcher never restarts a run guarded by a state file alone", file=sys.stderr)
    pid = run_watch.watcher_pid(marker) if keep else run_watch.spawn(marker, run_watch.flags_of(caps),
                                                                       Path(__file__).resolve())
    if pid is None:
        print(f"at: run-guard: the watcher did not start (see {marker}.watch.log)", file=sys.stderr)
        return 1
    if keep:
        print(f"run-guard: watcher pid {pid} is already running; the caps of a live watcher are kept. To change "
              "them, `at run-guard disarm`, then `at run-guard arm --watch ...`, which starts a new count")
    else:
        print(f"run-guard: watcher pid {pid} is running; it restarts this session only if its process dies "
              "(a watch record left by an earlier watcher keeps its count, and new caps can only lower it)")
    rec = run_watch.open_record(marker, {} if keep else caps)  # the record that watcher works from
    left = max(0, rec["max_resumes"] - rec["used"])
    print(f"run-guard: {left} of {rec['max_resumes']} restarts left")
    if left == 0:
        print("run-guard: warning: no restarts are left, so the watcher only reports. To restart again, "
              "`at run-guard disarm`, then `at run-guard arm --watch ...`, which starts a new count", file=sys.stderr)
    return 0


def notify_chats(repo: Path | None = None) -> str:
    """Which chats send owner notices: `all`, or `opt-in` (the default: only a chat that ran `at notify on`).

    AGENTS_NOTIFY_CHATS, else `git config agents.notifyChats` read in `repo` (else the current directory); any other
    value counts as `opt-in`.
    """
    value = os.environ.get("AGENTS_NOTIFY_CHATS", "").strip()
    if not value:
        done = _run_capture(["git", *(["-C", str(repo)] if repo else []), "config", "agents.notifyChats"])
        value = done.stdout.strip() if done and done.returncode == 0 else ""
    return "all" if value.lower() == "all" else "opt-in"


def notify_chat_on(session: str) -> bool:
    """Whether the chat `session` sends owner notices: always under `all`, else only after `at notify on` in it."""
    return notify_chats() == "all" or (run_guard_dir() / f"{session}.notify").is_file()


def _notify_switch(verb: str) -> int:
    """`at notify on|off|status`: switch owner notices for the chat this runs in (its session id)."""
    from lease import session_id
    import run_watch
    session = session_id()
    if not run_watch.ID_RE.fullmatch(session or ""):
        print("at notify: this harness exposes no session id (CLAUDE_CODE_SESSION_ID or CODEX_SESSION_ID); "
              "set `git config agents.notifyChats all` to notify from every chat", file=sys.stderr)
        return 3
    flag = run_guard_dir() / f"{session}.notify"
    if verb == "on":
        flag.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        flag.touch(mode=0o600)
    elif verb == "off":
        flag.unlink(missing_ok=True)
    command = notify_command()
    chats = notify_chats()
    state = "on" if chats == "all" or flag.is_file() else "off"
    print(f"owner notices in this chat: {state}" + (" (agents.notifyChats is all)" if chats == "all" else ""))
    if not command:
        print("no notify command is set, so nothing is delivered: "
              "`git config --global agents.notifyCommand '<command>'` (see README, Owner notifications)")
    elif verb == "off" and chats == "all":
        print("every chat notifies while agents.notifyChats is all; unset it to make chats opt in")
    return 0


def cmd_notify(args: argparse.Namespace) -> int:
    """Send <title> (argv) and stdin (body) to the owner's notify command. Exits 1 only when a configured send fails
    (it ran and failed, timed out or could not start); 0 when it sent, the event was sent before, or no command is
    configured (nothing to send is not a failure). The hooks ignore the code; the run watcher (run_watch.py) records a
    once-only event as sent only on 0, so a failed send is tried again on its next tick.

    The command is AGENTS_NOTIFY_CMD or `git config agents.notifyCommand` read in THIS working directory
    (the hook starts us in the Stop payload's cwd), split like a shell command line and run WITHOUT a shell, with <title> appended as its last argument.
    With --session, the notice belongs to that chat and is sent only when the chat opted in (`at notify on`) or
    `agents.notifyChats` is `all`; without it (the supervisor, a manual test) it is always sent.
    stdin is read to its end: a caller must close it (the hook pipes the body)."""
    rest = list(args.rest)
    if len(rest) == 1 and rest[0] in ("on", "off", "status"):
        return _notify_switch(rest[0])
    opts = {}
    for flag in ("--event", "--session"):
        if flag in rest and rest.index(flag) + 1 < len(rest):
            i = rest.index(flag)
            opts[flag] = rest[i + 1]
            del rest[i:i + 2]
    event, session = opts.get("--event", ""), opts.get("--session", "")
    if len(rest) != 1 or (event and not session):
        die("usage: at notify <title> [--event KEY --session ID]  (body on stdin)", code=2)
    argv = notify_command()
    if session and not notify_chat_on(session):
        return 0  # a chat's notice, and that chat has not opted in: nothing to send
    if not argv or (event and not all(re.fullmatch(r"[A-Za-z0-9._-]+", x) for x in (event, session))):
        return 0  # nothing configured, or a name that is not a plain name: no key is created
    fd = None
    if event:  # the exclusive create is the dedupe: only its creator sends; a failed send removes it again
        sent = run_guard_dir() / (session + ".sent")
        with contextlib.suppress(OSError):
            sent.mkdir(mode=0o700, exist_ok=True)
        try:
            fd = os.open(sent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.close(os.open(event, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd))
        except FileExistsError:
            return 0
        except OSError:  # .sent is unusable (read-only, a file, a symlink we do not follow): send, undeduped
            fd = None
    try:
        timeout = float(os.environ.get("AGENTS_NOTIFY_TIMEOUT", ""))  # tests shorten it; anything else is 10 s
    except ValueError:
        timeout = 10
    timeout = timeout if 0.1 <= timeout <= 10 else 10
    body = "" if sys.stdin.isatty() else sys.stdin.read(4000)
    sent_ok = False
    try:  # the owner's program: the title is its last argument and the body its stdin; no shell reads either
        proc = subprocess.Popen(argv + [rest[0]], stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            proc.communicate(body.encode(errors="replace"), timeout=timeout)
            sent_ok = proc.returncode == 0
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, 9)
            proc.wait()
    except (OSError, ValueError):
        pass
    if fd is not None and not sent_ok:  # it never left: the same event may be sent later
        with contextlib.suppress(OSError):
            os.unlink(event, dir_fd=fd)
    return 0 if sent_ok else 1


def _opts(rest: list[str], names: tuple[str, ...], usage: str) -> dict[str, list[str]]:
    """`--name value` pairs of `rest` (repeatable); anything else is a usage error."""
    out: dict[str, list[str]] = {n: [] for n in names}
    if len(rest) % 2 or any(rest[i] not in names for i in range(0, len(rest), 2)):
        die(usage, code=2)
    for i in range(0, len(rest), 2):
        out[rest[i]].append(rest[i + 1])
    return out


def _rule_identity(who: str) -> tuple[str, str]:
    """(identity the file keeps, where it came from): `.` (this checkout's origin push URL), `*`, a host/owner/name
    identity, or a slug of the hub's .local/repos.map (its checkout's origin push URL)."""
    import grants
    if who == "*":
        return who, "all other repos"
    src, path, ident = who, None, None
    if who == ".":
        path = Path.cwd()
    elif "/" in who:
        ident = grants.repo_identity(who)
    else:
        import sup_workers
        try:
            path = sup_workers._repos(repo_root())[1].get(who)
        except sup_workers.Refused as e:
            raise grants.GrantError(str(e)) from None
    if path:
        ident, src = grants.repo_identity(grants._git(path, "remote", "get-url", "--push", "origin") or ""), f"{who} -> {path}"
    if not ident:
        raise grants.GrantError(f"{who!r} is not this checkout's origin, a host/owner/name or a slug of .local/repos.map")
    return ident, src


def cmd_grant(args: argparse.Namespace) -> int:
    """Owner grants (lib/grants.py). The owner runs the writes as `! at grant …`; the Bash hook denies them to an agent.
    Every refusal exits non-zero and says what is missing (fail closed)."""
    import grants  # lib/grants.py, next to this file
    usage = ("usage: at grant merge|revoke <scope> | level <strict|decide|full> <scope> | hub|unhub <path> | show [<TASK-ID>] "
             "| rule [unset] <.|*|host/owner/name|slug> <push|merge> <branch|glob> [allow|ask|deny] | check hub --repo DIR [--pr URL] [--state FILE]... (changed files on stdin) | check owner-only --reason R --line L\n"
             "  <scope>: <TASK-ID> | pack <name> | profile <name>")
    rest = list(args.rest)
    try:
        if rest[:1] in (["merge"], ["revoke"]) and len(rest) > 1:
            kind, name = grants.parse_scope(rest[1:])
            changes = [(kind, name, rest[0] == "merge", None)]
        elif rest[:1] == ["level"] and len(rest) > 2:
            kind, name = grants.parse_scope(rest[2:])
            changes = [(kind, name, None, rest[1])]
        elif rest[:1] in (["hub"], ["unhub"]) and len(rest) == 2:
            print(grants.set_hub(rest[1], rest[0] == "hub", "at grant " + " ".join(rest)))
            return 0
        elif rest[:1] == ["rule"] and len(rest) == 5:
            unset = rest[1] == "unset"
            who, action, target, *val = rest[2:] if unset else rest[1:]
            if unset == bool(val):
                die(usage, code=2)
            ident, src = _rule_identity(who)
            print(grants.set_rule(ident, action, target, None if unset else val[0]) + f" (repo {ident} from {src})")
            return 0
        elif rest[:1] == ["show"] and len(rest) <= 2:
            if len(rest) == 2:
                name = grants.parse_scope(rest[1:2])[1]
                eff = grants.effective(Path.cwd(), name)
                # no level record: say what the run uses (`decide` for an owner-started run). The run guard reads
                # `level <name>` as a record and `runs as <name>` as the default, so keep both shapes.
                runs = "" if eff["level"] or grants.level(Path.cwd(), name) == "strict" else \
                    f", runs as {grants.level(Path.cwd(), name)} (owner-started run)"
                print(f"grant {rest[1].upper()}: merge {'allowed' if eff['merge'] else 'not granted'}; "
                      f"level {eff['level'] or 'unset'}{runs}" + (f" ({', '.join(eff['from'])})" if eff["from"] else ""))
            for line in grants.status_lines(Path.cwd()) if len(rest) == 1 else []:
                print(line)
            import git_rules
            rules, err = git_rules.load() if len(rest) == 1 else ({}, "")
            for line in [f"git rules BROKEN, reads deny: {err}"] if err else [f"rule {r}: {json.dumps(e)}" for r, e in rules.items()]:
                print(line)
            return 0
        elif rest[:2] == ["check", "hub"]:
            opts = _opts(rest[2:], ("--repo", "--state", "--pr"), usage)
            if len(opts["--repo"]) != 1 or len(opts["--pr"]) > 1:
                die(usage, code=2)
            state = "\n".join(Path(f).read_text(errors="replace") for f in opts["--state"])
            files = sys.stdin.read().splitlines() if not sys.stdin.isatty() else []
            pr_repo = grants.repo_identity(opts["--pr"][0]) or "" if opts["--pr"] else ""
            if grants.is_hub(opts["--repo"][0], files, state, pr_repo):
                print("hub")
                return 0
            print("not hub: the PR's repo has no `at grant hub` record, and the PR is not a docs-only change touching "
                  "docs/tasks_manager/ in a ledger repo whose code lives elsewhere (code_repo: or a Repos slug in "
                  ".local/repos.map)")
            return 1
        elif rest[:2] == ["check", "owner-only"]:
            opts = _opts(rest[2:], ("--reason", "--line"), usage)
            if len(opts["--reason"]) != 1 or len(opts["--line"]) != 1:
                die(usage, code=2)
            if grants.owner_only_match(opts["--reason"][0], opts["--line"][0]):
                print("owner-only")
                return 0
            print("not owner-only: the reason is not a whole item of the Owner only: line")
            return 1
        else:
            die(usage, code=2)
        for line in grants.record(Path.cwd(), changes, "command", "at grant " + " ".join(rest)):
            print(line)
        return 0
    except (grants.GrantError, OSError) as e:
        die(f"grant: {e}", code=1)
    return 1


def cmd_pr(args: argparse.Namespace) -> int:
    import pr_merge  # lib/pr_merge.py, next to this file
    return pr_merge.main(list(args.rest))


def cmd_migrate(args: argparse.Namespace) -> int:
    import migrate  # lib/migrate.py
    return migrate.cmd_migrate(args, sys.modules[__name__])


def cmd_models(args: argparse.Namespace) -> int:
    import model_policy  # lib/model_policy.py, next to this file
    return model_policy.main(list(args.rest), repo_root())


def cmd_peer(args: argparse.Namespace) -> int:
    import peer  # lib/peer.py, next to this file
    found = find_tasks_root()  # only --role implementer needs it; peer.py reports a missing one
    scripts = found / "skills" / "task-ledger" / "scripts" if found else None
    return peer.main(list(args.rest), repo_root(), core_root(), scripts)


def dispatch_dir() -> Path:
    base = os.environ.get("AGENTS_DISPATCH_DIR")
    if base:
        return Path(base)
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "agents-template" / "dispatch"


def cmd_dispatch(args: argparse.Namespace) -> int:
    """`at dispatch enable|disable|status`: the checkout default of dispatch-first mode. hooks/dispatch-mode.sh reads
    `git config --local agents.dispatch first`; a session's typed `dispatch on|off` (its session file) wins over it."""
    usage = "usage: at dispatch enable | disable | status"
    rest = list(args.rest)
    if rest in (["-h"], ["--help"]):
        print(usage)
        return 0
    if len(rest) != 1 or rest[0] not in ("enable", "disable", "status"):
        die(usage, code=2)
    repo = repo_root()

    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(repo), "config", "--local", *a], capture_output=True, text=True, check=False)

    if rest[0] == "enable":
        proc = git("agents.dispatch", "first")
        if proc.returncode != 0:
            die(f"dispatch: git config failed: {proc.stderr.strip()}")
        print("dispatch-first: on by default in this checkout (local git config agents.dispatch=first). "
              "New and compacted sessions get the rules; type `dispatch off` to turn it off for one session.")
        return 0
    if rest[0] == "disable":
        git("--unset-all", "agents.dispatch")  # exit 5 when it was not set: already off
        print("dispatch-first: off by default in this checkout")
        return 0
    from lease import session_id
    session = session_id()
    typed = ""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", session):
        with contextlib.suppress(OSError):
            typed = (dispatch_dir() / session).read_text(errors="replace")[:8].strip()
    if typed in ("on", "off"):
        mode, source = typed, f"this session, typed `dispatch {typed}`"
    elif git("--get", "agents.dispatch").stdout.strip() == "first":
        mode, source = "on", "this checkout, git config --local agents.dispatch first"
    else:
        mode, source = "off", "default"
    print(f"dispatch-first: {mode} ({source})")
    if mode == "on" and session and typed != "off":
        count = ""
        with contextlib.suppress(OSError):
            count = "".join(c for c in (dispatch_dir() / f"{session}.count").read_text()[:12] if c.isdigit())
        print(f"dispatch-first: {count or 0} direct work call(s) in this owner turn")
    return 0


def _enable_extras(repo: Path) -> str:
    """Enable the agents-extras plugin in the repo's settings; 'created', 'merged' or 'kept'."""
    seed = json.loads((core_root() / "seed" / "settings.json").read_text())
    return merge_settings_json(repo / ".claude" / "settings.json", {
        "extraKnownMarketplaces": {MARKETPLACE: seed["extraKnownMarketplaces"][MARKETPLACE]},
        "enabledPlugins": {f"agents-extras@{MARKETPLACE}": True},
    })


def cmd_addon(args: argparse.Namespace) -> int:
    import addons  # lib/addons.py, next to this file
    return addons.main(list(args.rest), repo_root(), _enable_extras)


def cmd_ruling(args: argparse.Namespace) -> int:
    import rulings  # lib/rulings.py
    return rulings.main(args, repo_root())


def cmd_repos_check(args: argparse.Namespace) -> int:
    return _run_tasks_script("check_repos_config.sh", list(args.rest))


def cmd_version(args: argparse.Namespace) -> int:
    print(version())
    return 0


def cmd_seed_path(args: argparse.Namespace) -> int:
    seed = core_root() / "seed" / "AGENTS.md"
    if not seed.is_file():
        die(f"agents-core seed is missing: {seed}")
    print(seed)
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="at", description="agents-template CLI: seed, check and install the agent contract.")
    sub = parser.add_subparsers(dest="command")

    p_init = sub.add_parser("init", help="write the downstream seed into this repo")
    p_init.add_argument("--with-tasks", action="store_true",
                        help="seed docs/tasks_manager, docs/areas and docs/resources")
    p_init.add_argument("--with-artifacts", action="store_true", help="seed artifacts/README.md")
    p_init.add_argument("--with-workbooks", action="store_true", help="seed workbooks/README.md")
    p_init.add_argument("--with-repos", action="store_true", help="seed .config/repos.project.md")
    p_init.add_argument("--all", action="store_true", help="all of the above")
    p_init.set_defaults(func=cmd_init)

    p_doctor = sub.add_parser("doctor", help="check this repo against the contract")
    doctor_harness = p_doctor.add_mutually_exclusive_group()
    doctor_harness.add_argument("--claude", action="store_true",
                                help="also require Claude runtime readiness")
    doctor_harness.add_argument("--codex", action="store_true",
                                help="also require Codex runtime readiness")
    doctor_harness.add_argument("--all", dest="all_harnesses", action="store_true",
                                help="require both Claude and Codex runtime readiness")
    doctor_harness.add_argument("--usage", metavar="TASK-ID",
                                help="show receipt-linked routing and usage for one task without writing a report")
    p_doctor.add_argument("--context", action="store_true",
                          help="inspect checkout compaction declarations and the safe-boundary handoff budget")
    p_doctor.add_argument("--drift", action="store_true",
                          help="print one line if the repo is behind the plugin seed, else nothing; "
                               "always exits 0 (used by the session-start hook)")
    p_doctor.set_defaults(func=cmd_doctor)

    p_boot = sub.add_parser("bootstrap", help="install the plugins for this machine")
    p_boot.add_argument("--local", metavar="DIR", help="use a local marketplace checkout as source")
    p_boot.add_argument("--claude", action="store_true", help="only set up Claude Code")
    p_boot.add_argument("--codex", action="store_true", help="only set up Codex")
    p_boot.add_argument("--tasks", action="store_true", help="also install agents-tasks")
    p_boot.add_argument("--extras", action="store_true", help="also install agents-extras")
    p_boot.add_argument("--personal", action="store_true", help="also install agents-personal")
    p_boot.add_argument("--clean-global-skills", action="store_true",
                        help="list stale global skill symlinks from the legacy layout")
    p_boot.add_argument("--yes", action="store_true", help="actually remove them")
    p_boot.set_defaults(func=cmd_bootstrap)

    p_update = sub.add_parser("update", help="refresh this machine's plugins from the marketplace")
    p_update.add_argument("--check", action="store_true",
                          help="report what is installed without changing anything")
    p_update.add_argument("--claude", action="store_true", help="only update Claude Code")
    p_update.add_argument("--codex", action="store_true", help="only update Codex")
    p_update.set_defaults(func=cmd_update)

    p_migrate = sub.add_parser(
        "migrate", help="convert a legacy `_base/`/`playbooks/` downstream to the plugin layout")
    p_migrate.add_argument("--dry-run", action="store_true",
                           help="print the plan and change nothing (the default)")
    p_migrate.add_argument("--yes", action="store_true", help="actually apply the plan")
    p_migrate.add_argument("--commit", action="store_true",
                           help="commit the migration when it succeeds")
    p_migrate.add_argument("--keep-tasks", action="store_true",
                           help="seed the task ledger even without docs/tasks_manager/_todos")
    p_migrate.add_argument("--no-tasks", action="store_true", help="never seed the task ledger")
    p_migrate.add_argument("--allow-untracked", action="store_true",
                           help="allow a working tree with untracked-only dirtiness (git status "
                                "--porcelain has only `??` entries); --commit never `git add -A`s "
                                "them, it stages only tracked changes and paths migrate itself "
                                "created or merged")
    p_migrate.set_defaults(func=cmd_migrate)

    p_ledger = sub.add_parser("ledger", help="sync | check | rotate-log <TASK_ID>|--all")
    p_ledger.add_argument("action", choices=("sync", "check", "rotate-log"))
    p_ledger.add_argument("task_id", nargs="?")
    p_ledger.add_argument("--all", action="store_true",
                          help="rotate-log: every task whose execution log is over the limit")
    p_ledger.set_defaults(func=cmd_ledger)

    p_design = sub.add_parser("design", help="sync | check | stale: the design trees under docs/resources/<area>/design/")
    p_design.add_argument("action", choices=("sync", "check", "stale"))
    p_design.set_defaults(func=cmd_design)

    p_explore = sub.add_parser("explore", help="exploratory-test ledger and findings: build | next | record | fingerprint | known")
    p_explore.add_argument("--dir", help="harness folder, default tests/e2e-explore")
    p_explore.add_argument("rest", nargs=argparse.REMAINDER)
    p_explore.set_defaults(func=cmd_explore)

    p_reserve = sub.add_parser("reserve", help="reserve an inbox idea or task filename")
    p_reserve.add_argument("rest", nargs=argparse.REMAINDER)
    p_reserve.set_defaults(func=cmd_reserve)

    p_task = sub.add_parser("task", help="brief <TASK_ID> --phase N | brief --check FILE | wait-check <TASK_FILE> | restore <TASK_ID> | handoff --task ID PATH | run-state init|check|show|set <TASK_ID> | log <TASK_ID> TEXT | tick <TASK_ID> --phase N|--acceptance | phase start|package|verdicts|commit <TASK_ID> N | run <TASK_ID> | size <TASK_ID> --phase N|--final | report <TASK_ID>... [--since REV] | status [<ID>...|--all]")
    p_task.add_argument("rest", nargs=argparse.REMAINDER)
    p_task.set_defaults(func=cmd_task)

    p_context = sub.add_parser("context", help="what filled the context of one Claude Code session: compactions, growth "
                                               "by source, re-attached skills")
    which = p_context.add_mutually_exclusive_group()
    which.add_argument("--transcript", metavar="PATH")
    which.add_argument("--session", metavar="ID")
    p_context.add_argument("--segments", action="store_true", help="add one line per segment between compactions")
    p_context.add_argument("--detail", action="store_true", help="add the Bash command and Read extension tables")
    p_context.set_defaults(func=cmd_context)

    p_guard = sub.add_parser("run-guard", help="arm [--watch ...] <TASK_ID|state.md>... | status | disarm | watch | context: the Stop "
                             "hook keeps this session from ending a turn while the armed run is open")
    p_guard.add_argument("rest", nargs=argparse.REMAINDER)
    p_guard.set_defaults(func=cmd_run_guard)

    p_lease = sub.add_parser("lease", help="take|release|list|clear|run: host-wide single-holder leases on shared resources")
    p_lease.add_argument("rest", nargs=argparse.REMAINDER)
    p_lease.set_defaults(func=cmd_lease)

    p_check = sub.add_parser("check", help="[--base REV] [--skip-commands] [--json]: the gate before a push of a code checkout "
                                           "(.agents/checks.json commands, flags on added code); a pass stamps HEAD")
    p_check.add_argument("--base", metavar="REV")
    p_check.add_argument("--skip-commands", action="store_true")
    p_check.add_argument("--json", action="store_true")
    p_check.add_argument("--install-hook", action="store_true")
    p_check.add_argument("--uninstall-hook", action="store_true")
    p_check.add_argument("--print-hook", action="store_true")
    p_check.set_defaults(func=cmd_check)

    p_wt = sub.add_parser("worktrees", help="[prune [--yes]]: list this repo's worktrees; prune removes the clean ones whose "
                                             "branch is merged or whose upstream is gone (without --yes it only lists them)")
    p_wt.add_argument("action", nargs="?", choices=["prune"])
    p_wt.add_argument("--yes", action="store_true")
    p_wt.set_defaults(func=cmd_worktrees)

    p_ses = sub.add_parser("sessions", help="[--notice]: list the live Claude Code sessions of this repo and its worktrees")
    p_ses.add_argument("--notice", action="store_true", help="one line when another session is live, else nothing")
    p_ses.set_defaults(func=cmd_sessions)

    p_job = sub.add_parser("job", help="run --name N [--wait] -- CMD | wait N | list | stop N: named detached jobs, one blocking wait")
    p_job.add_argument("rest", nargs=argparse.REMAINDER)
    p_job.set_defaults(func=cmd_job)

    p_wait = sub.add_parser("wait", help="--file F --match RE [--fail RE] [--timeout S]: block until a line of a job log or run-folder file matches")
    import job
    job.add_wait_args(p_wait)
    p_wait.set_defaults(func=cmd_wait)

    import sup  # lib/sup.py: `at sup …`, the supervisor commands
    sup.add_parser(sub)

    p_notify = sub.add_parser("notify", help="<title> [--event KEY --session ID]: send title + stdin to the owner's "
                              "notify command (git config agents.notifyCommand or AGENTS_NOTIFY_CMD); "
                              "on|off|status: owner notices for this chat")
    p_notify.add_argument("rest", nargs=argparse.REMAINDER)
    p_notify.set_defaults(func=cmd_notify)

    p_grant = sub.add_parser("grant", help="merge|revoke <scope> | level <strict|decide|full> <scope> | hub|unhub <path> | show | check "
                                           "hub|owner-only: owner grants (run by the owner as `! at grant …`)")
    p_grant.add_argument("rest", nargs=argparse.REMAINDER)
    p_grant.set_defaults(func=cmd_grant)

    p_pr = sub.add_parser("pr", help="merge <PR-URL> --task ID | stack <PR-URL> --branch NAME --task ID | stack --rebase|--push "
                                     "NAME --task ID | status --task ID [--wait S] | ready --task ID [--dry-run] (run by a worker, "
                                     "not the coordinator): the pull requests and merge gate of a run",
                           description="at pr merge | stack | status --task ID [--wait S [--interval S]] | ready --task ID "
                                       "[--dry-run] [--repo PATH] [--title T] [--body-file F]. `ready` runs the code repo's "
                                       "`ship` list and is run by a worker, not the coordinator.")
    p_pr.add_argument("rest", nargs=argparse.REMAINDER)
    p_pr.set_defaults(func=cmd_pr)

    import review_policy
    p_review = sub.add_parser("review-policy", help="resolve checkout and hub review requirements at pinned Git revisions")
    review_policy.configure(p_review)
    p_review.set_defaults(func=lambda args: review_policy.main(args, repo_root()))

    p_peer = sub.add_parser("peer", help="enable <cli>[:<model>]... [--required] | disable | status | brief --goal G --out F | run --role R --brief F --out F [--state S --phase N] | cap --report F --followup ID...: "
                                         "read-only second opinion from the other agent CLI, or its "
                                         "implementer when the owner asked (--role implementer --state)")
    p_peer.add_argument("rest", nargs=argparse.REMAINDER)
    p_peer.set_defaults(func=cmd_peer)

    p_models = sub.add_parser("models", help="show | resolve <role> [--provider P] [--variant V] [--tier T] [--fallback]: the provider, model and "
                                             "effort a role runs on (model-policy.json, overridden by .agents/model-policy.json)")
    p_models.add_argument("rest", nargs=argparse.REMAINDER)
    p_models.set_defaults(func=cmd_models)
    p_dispatch = sub.add_parser("dispatch", help="enable | disable | status: dispatch-first mode as this checkout's "
                                                 "default (local git config); `dispatch on|off` typed in a session wins")
    p_dispatch.add_argument("rest", nargs=argparse.REMAINDER)
    p_dispatch.set_defaults(func=cmd_dispatch)

    import rulings
    p_ruling = sub.add_parser("ruling", help="add | list: the owner's standing answers, in .agents/rulings.md")
    rulings.configure(p_ruling)
    p_ruling.set_defaults(func=cmd_ruling)

    p_addon = sub.add_parser("addon", help="list | status | enable <name>... | disable <name>...: optional "
                                           "tools (browser, shadcn) a repository switches on for itself")
    p_addon.add_argument("rest", nargs=argparse.REMAINDER)
    p_addon.set_defaults(func=cmd_addon)

    p_repos = sub.add_parser("repos-check", help="validate .config/repos.project.md")
    p_repos.add_argument("rest", nargs=argparse.REMAINDER)
    p_repos.set_defaults(func=cmd_repos_check)

    p_seed_path = sub.add_parser("seed-path", help="print the active seed AGENTS.md path")
    p_seed_path.set_defaults(func=cmd_seed_path)

    p_version = sub.add_parser("version", help="print the agents-core plugin version")
    p_version.set_defaults(func=cmd_version)
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help(sys.stderr)
        return 2
    if args.command == "init" and args.all:
        args.with_tasks = args.with_artifacts = args.with_workbooks = args.with_repos = True
    return args.func(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        raise SystemExit(130)
