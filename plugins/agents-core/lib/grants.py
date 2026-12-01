#!/usr/bin/env python3
"""Owner grants: the one store of merge grants and autonomy levels, and the matchers the run guard and the
supervisor share (is_hub, owner_only_match). The only reader and writer of the store. stdlib only.

Store: ${XDG_STATE_HOME:-~/.local/state}/agents-template/grants/<repo-key>/<kind>-<name>.json, kind task|pack|profile:
  {"merge": true|false|null, "level": "strict|decide|full"|null, "by": "owner", "how": "chat|command",
   "line": "<owner text>", "ts"}       null = not set by this scope
  hub.json: {"hub": true, "repo": "host/owner/name", "by", "how", "line", "ts"}: the owner marked this repo the hub
  (`at grant hub <path>`); a PR is a marker-hub PR only when its url names that repo
<repo-key>: <name>-<sha1 of the git common dir, 12 hex>, so every worktree of a checkout shares its grants.
Writers: `at grant` (run by the owner as `! at grant …`; the Bash hook denies it to an agent) and
hooks/owner-grant.sh (`python3 grants.py prompt <cwd>`, the prompt on stdin, filtered as below).
A scope belongs to the repo of the cwd: a task is open in its docs/tasks_manager/_todos/, a pack or profile is a
supervisor profile's whose hub is that repo. Lookup is task over pack over profile, field by field. A merge grant on
a profile is refused. A grant ends when its task leaves _todos/ (archived), its pack is closed, or the owner revokes it.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import sup_state  # lib/sup_state.py, next to this file: read_json, and the supervisor profiles (read, never created)

LEVELS = ("strict", "decide", "full")
TASK = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+\Z")
NAME = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
PHRASE = re.compile(r"(allow merge|revoke merge|autonomy (strict|decide|full)) (.+)\Z")  # on a lowercased line
NO_OWNER_ENV = ("AGENTS_NO_OWNER_INPUT", "AGENTS_SUPERVISOR", "AGENTS_SUP_TASK")  # sessions the owner never types in


class GrantError(ValueError):
    pass


def store_root() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "agents-template" / "grants"


def _git(cwd, *args) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def repo_key(cwd) -> str | None:
    common = _git(cwd, "rev-parse", "--git-common-dir")
    if not common:
        return None
    common_dir = (Path(cwd) / common).resolve()
    name = common_dir.parent.name if common_dir.name == ".git" else common_dir.name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)[:40] or "repo"
    return f"{name}-{hashlib.sha1(str(common_dir).encode()).hexdigest()[:12]}"


def parse_scope(words: list[str]) -> tuple[str, str]:
    if len(words) == 1 and TASK.match(words[0].upper()):
        return "task", words[0].upper()
    if len(words) == 2 and words[0].lower() in ("pack", "profile") and NAME.match(words[1].lower()):
        return words[0].lower(), words[1].lower()
    raise GrantError(f"scope {' '.join(words)!r} must be <TASK-ID>, pack <name> or profile <name>")


def label(kind: str, name: str) -> str:
    return name if kind == "task" else f"{kind} {name}"


# ---- supervisor profiles whose hub is this repo --------------------------------------

def _profiles_for(key: str) -> list[str]:
    try:
        names = sorted(p.name for p in sup_state.root().iterdir() if p.is_dir() and NAME.match(p.name))
    except OSError:
        return []
    out = []
    for n in names:
        hub = sup_state.read_json(sup_state.root() / n / "config.json", {}).get("hub")
        if isinstance(hub, str) and repo_key(hub) == key:
            out.append(n)
    return out


def _packs(key: str) -> list[dict]:
    return [p for prof in _profiles_for(key)
            for p in (sup_state.read_json(f, {}) for f in sorted((sup_state.root() / prof / "packs").glob("*.json"))) if p]


def check_scope(key: str, root, kind: str, name: str) -> None:
    """GrantError unless the scope belongs to the repo `key` (checkout `root`) and is still open."""
    if kind == "task":
        if not list((Path(root) / "docs" / "tasks_manager" / "_todos").glob(f"{name}-*.md")):
            raise GrantError(f"{name} is not an open task in {root}/docs/tasks_manager/_todos/")
    elif kind == "pack":
        if not any(p.get("name") == name and p.get("state") != "closed" for p in _packs(key)):
            raise GrantError(f"pack {name} is not an open pack of a supervisor profile whose hub is this repo")
    elif name not in _profiles_for(key):
        raise GrantError(f"profile {name} is not a supervisor profile whose hub is this repo")


def _in_force(key: str, root, kind: str, name: str) -> bool:
    try:
        check_scope(key, root, kind, name)
        return True
    except GrantError:
        return False


def _where(cwd) -> tuple[str, str]:
    key, root = repo_key(cwd), _git(cwd, "rev-parse", "--show-toplevel")
    if not key or not root:
        raise GrantError(f"{cwd} is not inside a git checkout")
    return key, root


# ---- write ---------------------------------------------------------------------------

def describe(rec: dict) -> str:
    parts = {True: ["merge allowed"], False: ["merge revoked"]}.get(rec.get("merge"), [])
    parts += [f"level {rec['level']}"] if rec.get("level") in LEVELS else []
    parts += ["this repo is the hub"] if rec.get("hub") is True else []
    return "; ".join(parts) or "nothing set"


def record(cwd, changes: list[tuple[str, str, bool | None, str | None]], how: str, line: str) -> list[str]:
    """Write every (kind, name, merge, level) change for the repo of `cwd`, or none (GrantError). Returns one
    "Recorded for <scope>: …" line per change."""
    key, root = _where(cwd)
    for kind, name, merge, level in changes:
        if merge is not None and kind == "profile":
            raise GrantError("a merge grant is per task or pack, never per profile")
        if level is not None and level not in LEVELS:
            raise GrantError(f"level must be one of {', '.join(LEVELS)}")
        check_scope(key, root, kind, name)
    recs = {}
    for kind, name, merge, level in changes:
        path = store_root() / key / f"{kind}-{name}.json"
        rec = recs.get(path) or sup_state.read_json(path, {}) or {"merge": None, "level": None}
        rec["merge"] = rec.get("merge") if merge is None else merge
        rec["level"] = rec.get("level") if level is None else level
        recs[path] = rec
    _write_all(key, recs, how, line)
    return [f"Recorded for {label(*p.stem.split('-', 1))}: {describe(r)}" for p, r in recs.items()]


def _write_all(key: str, recs: dict, how: str, line: str) -> None:
    """Every temp file first, then every rename: an error before the renames leaves the store as it was."""
    d = store_root() / key
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    temps = []
    try:
        for path, rec in recs.items():
            rec.update(by="owner", how=how, line=line[:300], ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
            temps.append((tmp, path))
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(rec, fh)
    except BaseException:
        for tmp, _ in temps:
            Path(tmp).unlink(missing_ok=True)
        raise
    for tmp, path in temps:
        os.replace(tmp, path)


def repo_identity(url: str) -> str | None:
    """`host/owner/name`, lowercased, of a remote or PR url (https, ssh://, scp-style git@host:o/n); None otherwise."""
    m = re.match(r"(?:https?://|ssh://)?(?:[^@/\s]+@)?([A-Za-z0-9.-]+)(?::[0-9]+)?[:/]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)"
                 r"(?:\.git)?(?:/pull/[0-9]+)?/?\Z", url.strip())
    return "/".join(m.groups()).lower() if m else None


def set_hub(path, on: bool, line: str) -> str:
    """`at grant hub|unhub <path>`: the owner's explicit hub marker for the checkout at `path`. It records the repo's
    `host/owner/name`, read from its origin remote now and shown to the owner; only a PR of that repo is a hub PR."""
    key, root = _where(path)
    if on:
        ident = repo_identity(_git(root, "remote", "get-url", "origin") or "")
        if not ident:
            raise GrantError(f"{root} has no origin remote to read the hub's host/owner/name from")
        _write_all(key, {store_root() / key / "hub.json": {"hub": True, "repo": ident}}, "command", line)
        code = [f for f in (_git(root, "ls-files") or "").splitlines() if not f.startswith(("docs/", ".config/"))]
        warn = (f"\nWarning: this repo also tracks {len(code)} file(s) outside docs/ and .config/ (for example "
                f"{', '.join(code[:3])}): every PR of {ident} now merges without a merge grant. If it holds code, "
                f"run `at grant unhub {root}`.") if code else ""
        return f"Recorded for {root}: this repo ({ident}) is the hub{warn}"
    (store_root() / key / "hub.json").unlink(missing_ok=True)
    return f"Recorded for {root}: not marked as the hub"


def hub_marked(pr_repo: str) -> bool:
    """True when an owner `at grant hub` record names `pr_repo` (`host/owner/name`)."""
    return bool(pr_repo) and any(rec.get("hub") is True and rec.get("repo") == pr_repo.lower()
                                 for rec in (sup_state.read_json(f, {}) for f in store_root().glob("*/hub.json")))


def from_prompt(prompt: str, cwd, env=os.environ) -> list[str]:
    """The typed-message path (D1a): records only a prompt made of grant phrases alone, one per line, with no `<`
    (no notification or teammate wrapper), in an interactive session the owner types in, for scopes of the cwd's repo.
    Anything else records nothing and returns []."""
    if any(env.get(k) for k in NO_OWNER_ENV) or env.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        return []  # a session started by the supervisor or the watchdog, or a headless `claude -p` (entrypoint sdk-cli)
    if "<" in prompt or len(prompt) > 2000:
        return []
    lines = [" ".join(x.split()) for x in prompt.strip().splitlines() if x.strip()]
    changes = []
    for line in lines:
        m = PHRASE.match(line.lower())
        if not m:
            return []
        try:
            kind, name = parse_scope(m.group(3).split())
        except GrantError:
            return []
        if m.group(2):
            changes.append((kind, name, None, m.group(2)))
        elif kind == "profile":
            return []
        else:
            changes.append((kind, name, m.group(1) == "allow merge", None))
    if not changes:
        return []
    try:
        return record(cwd, changes, "chat", " / ".join(lines))
    except GrantError:
        return []


# ---- read ----------------------------------------------------------------------------

def in_force(cwd) -> list[tuple[str, dict]]:
    """(scope label, record) of every grant in force for the repo of `cwd`; [] outside a checkout."""
    try:
        key, root = _where(cwd)
    except GrantError:
        return []
    out = []
    for f in sorted((store_root() / key).glob("*.json")):
        kind, _, name = f.stem.partition("-")
        rec = sup_state.read_json(f, {})
        if f.stem == "hub" and rec.get("hub") is True:
            out.append(("hub", rec))
        elif rec and kind in ("task", "pack", "profile") and _in_force(key, root, kind, name):
            out.append((label(kind, name), rec))
    return out


def status_lines(cwd) -> list[str]:
    def shown(value) -> str:
        return "".join(c for c in str(value) if c.isprintable())[:120]
    return [f"grant {scope}: {describe(rec)} (by {shown(rec.get('by', '?'))}, {shown(rec.get('how', '?'))}: "
            f"{shown(rec.get('line', ''))})" for scope, rec in in_force(cwd)]


def effective(cwd, task: str | None = None, pack: str | None = None, profile: str | None = None) -> dict:
    """{"merge": bool, "level": str|None, "from": [scope, …]} for a task: task over pack over profile, field by field.
    The pack defaults to the open pack holding the task. A profile never grants a merge."""
    out = {"merge": False, "level": None, "from": []}
    try:
        key, root = _where(cwd)
    except GrantError:
        return out
    if pack is None and task:
        pack = next((p["name"] for p in _packs(key) if task in p.get("tasks", []) and p.get("state") != "closed"
                     and isinstance(p.get("name"), str)), None)
    merge_set = False
    for kind, name in (("task", task), ("pack", pack), ("profile", profile)):
        if not name or not _in_force(key, root, kind, name):
            continue
        rec = sup_state.read_json(store_root() / key / f"{kind}-{name}.json", {})
        if not rec:
            continue
        if not merge_set and kind != "profile" and isinstance(rec.get("merge"), bool):
            out["merge"], merge_set = rec["merge"], True
            out["from"].append(f"merge: {label(kind, name)}")
        if out["level"] is None and rec.get("level") in LEVELS:
            out["level"] = rec["level"]
            out["from"].append(f"level: {label(kind, name)}")
    return out


def level(cwd, task: str | None = None, pack: str | None = None, profile: str | None = None) -> str:
    """The supervisor's autonomy level for a task (effective(): task over pack over profile); `strict` when none is set
    and on any error, so a broken store never widens what the tick may decide. Bounded by the git timeouts of _git."""
    try:
        found = effective(cwd, task, pack, profile)["level"]
    except Exception:  # noqa: BLE001 - fail to strict, whatever went wrong
        return "strict"
    return found if found in LEVELS else "strict"


# ---- shared matchers -----------------------------------------------------------------

def _norm(text: str) -> str:
    return " ".join(text.lower().split()).strip(" .*_`")  # markup too: `**Owner only:** merge, push`


GENERIC_DATA_LOSS = "anything that loses data"


def owner_only_match(reason: str, owner_only_line: str) -> bool:
    """True when `reason` is a whole comma- or semicolon-separated item of the `Owner only:` line (alone, or followed by
    `:` and details), compared after normalising case and spaces; never a substring. The generic item "anything that
    loses data or evidence" matches only a reason `data-loss: <path or command>`."""
    line = re.sub(r"^\W*owner only\W*:", "", owner_only_line.strip(), flags=re.I)
    items = [_norm(x) for x in re.split(r"[,;]", line) if _norm(x)]
    r = _norm(reason)
    for item in items:
        if item.startswith(GENERIC_DATA_LOSS):
            if r.startswith("data-loss:") and r[len("data-loss:"):].strip():
                return True
        elif r == item or r.startswith(item + ":"):
            return True
    return False


def run_repos(repo, state: str) -> list[Path]:
    """The checkouts a run's code lives in: `code_repo:` in state.md (relative to `repo`), then each `Repos` slug that
    `repo`/.local/repos.map resolves; an unknown slug resolves to nothing."""
    repo, out = Path(repo), []
    m = re.search(r"^code_repo:[ \t]*([^\s#]+)", state, re.M)
    if m:
        p = Path(m.group(1)).expanduser()
        out.append(p if p.is_absolute() else repo / p)
    m = re.search(r"^[|\s*]*Repos[*\s]*[|:](.*)$", state, re.M)
    if m:
        slugs = [s for s in re.split(r"[\s,|]+", m.group(1)) if re.fullmatch(r"[a-z][a-z0-9-]*", s)]
        try:
            rows = (repo / ".local" / "repos.map").read_text(errors="replace").splitlines()
        except OSError:
            rows = []
        paths = dict(x.split(":", 1) for x in rows if ":" in x and not x.lstrip().startswith("#"))
        paths = {k.strip(): v.strip() for k, v in paths.items()}
        out += [Path(paths[s]).expanduser() for s in slugs if paths.get(s)]
    return out


def _code_elsewhere(repo: Path, state: str) -> bool:
    return any(_other_repo(repo, p) for p in run_repos(repo, state))


def _other_repo(repo: Path, target: Path) -> bool:
    """`target` is a checkout of another repository: its git common dir differs. A worktree of `repo` is the same
    repo, and a target whose key cannot be read is not elsewhere (fail closed)."""
    key = repo_key(target)
    return key is not None and key != repo_key(repo)


def is_hub(repo, pr_files, state: str = "", pr_repo: str = "") -> bool:
    """Fail closed: a PR is a hub PR only when its repo `pr_repo` (`host/owner/name` of the PR url) is one the owner
    marked (`at grant hub <path>` recorded it), or when the local checkout `repo` holds the task ledger, the run's code
    lives elsewhere (`code_repo:` in state.md, or a `Repos` slug .local/repos.map resolves to another repo), every file
    the PR changes sits under docs/ or .config/ and at least one under docs/tasks_manager/. The second rule trusts the
    local checkout's identity (accepted residual). `repo` may be None (no local checkout)."""
    if hub_marked(pr_repo):
        return True
    files = [f.strip() for f in pr_files if f.strip()]
    if repo is None or not files or not (Path(repo) / "docs" / "tasks_manager").is_dir() \
            or not _code_elsewhere(Path(repo), state):
        return False
    return all(f.startswith(("docs/", ".config/")) and ".." not in f.split("/") for f in files) \
        and any(f.startswith("docs/tasks_manager/") for f in files)


def main(argv: list[str]) -> int:
    """`grants.py prompt <cwd>`: hooks/owner-grant.sh; the prompt on stdin, one recorded line per grant on stdout."""
    if len(argv) != 2 or argv[0] != "prompt":
        print("usage: grants.py prompt <cwd>  (prompt on stdin)", file=sys.stderr)
        return 2
    lines = from_prompt(sys.stdin.read(4000), argv[1])
    print("\n".join(lines))
    return 0 if lines else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
