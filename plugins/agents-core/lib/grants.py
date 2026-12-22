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
hooks/owner-grant.sh (`python3 grants.py prompt <cwd>`, the prompt on stdin, filtered as below). The same hook also turns
a plain owner yes into the one-use yes of an `ask` git rule (see "One-use yes" below; rules: lib/git_rules.py).
Owner phrases (from_prompt, one per line, whole line): `allow merge <scope>`, `revoke merge <scope>`,
`autonomy <strict|decide|full> <scope>`, `decide for <scope>` (= `autonomy decide <scope>`).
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
PHRASE = re.compile(r"(allow merge|revoke merge|autonomy (strict|decide|full)|decide for) (.+)\Z")  # on a lowercased line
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


def _guard_dir() -> Path:
    """at.py's run_guard_dir(), repeated here so grants.py stays a leaf module."""
    base = os.environ.get("AGENTS_RUN_GUARD_DIR")
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) if base else Path(state) / "agents-template" / "run-guard"


def armed(key: str, task: str) -> bool:
    """True when a run-guard marker (`at run-guard arm`, which agents-core:execute-plan runs) holds `task` in a checkout
    of the repo `key` and its run is not DONE. An unreadable guard dir or marker reads as not armed."""
    try:
        markers = [f for f in _guard_dir().iterdir() if f.is_file() and "." not in f.name]
    except OSError:
        return False
    for f in markers:
        try:
            with f.open(encoding="utf-8", errors="replace") as fh:
                lines = fh.read(65536).splitlines()
            status = f.with_name(f.name + ".status")
            if status.is_file() and "kind=DONE" in status.read_text(errors="replace").splitlines():
                continue
        except OSError:
            continue
        roots = [x.split("\t")[1] for x in lines if x.count("\t") == 2 and x.startswith("task\t") and x.endswith("\t" + task)]
        if any(repo_key(r) == key for r in roots):
            return True
    return False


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
                f"{', '.join(code[:3])}): every PR of {ident} now merges without a merge grant and agents push any branch of it with no question. If it holds code, "
                f"run `at grant unhub {root}`.") if code else ""
        return f"Recorded for {root}: this repo ({ident}) is the hub{warn}"
    (store_root() / key / "hub.json").unlink(missing_ok=True)
    return f"Recorded for {root}: not marked as the hub"


def set_rule(identity: str, action: str, target: str, verdict: str | None) -> str:
    """`at grant rule`: set (or, with verdict None, remove) one git rule in git-rules.json (lib/git_rules.py reads it).
    `identity` is `host/owner/name` or `*`. A broken file is refused, never overwritten."""
    import git_rules  # lazily: git_rules imports this module
    if action not in git_rules.ACTIONS or not target or target.split() != [target] or verdict not in (*git_rules.VERDICTS, None):
        raise GrantError(f"rule: <push|merge> <branch or glob, no spaces> <{'|'.join(git_rules.VERDICTS)}>; a force push has no rule")
    rules, err = git_rules.load()
    if rules is None:
        raise GrantError(f"git rules file is broken, fix or remove it first: {err}")
    rows = rules.setdefault(identity.lower(), {}).setdefault(action, {})
    if verdict:
        rows[target] = verdict
    elif rows.pop(target, None) is None:
        raise GrantError(f"no {action} rule {target!r} for {identity}")
    rules = {r: {a: m for a, m in e.items() if m} for r, e in rules.items()}
    f = git_rules.path()
    f.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({r: e for r, e in rules.items() if e}, fh, indent=1)
        os.replace(tmp, f)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return f"Recorded: {identity.lower()} {action} {target} " + (verdict or "removed")


def hub_marked(pr_repo: str) -> bool:
    """True when an owner `at grant hub` record names `pr_repo` (`host/owner/name`)."""
    return bool(pr_repo) and any(rec.get("hub") is True and rec.get("repo") == pr_repo.lower()
                                 for rec in (sup_state.read_json(f, {}) for f in store_root().glob("*/hub.json")))


def no_owner(env=os.environ) -> bool:
    """A session the owner never types in: supervisor, watchdog, peer run, or headless `claude -p`."""
    return any(env.get(k) for k in (*NO_OWNER_ENV, "AT_PEER_DEPTH")) or env.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk")


# One-use yes for an `ask` git rule: <store>/git-rules/{pending,yes}/<session>.json, bound to the session and the harness pid.

YES_WORDS = ("yes", "y", "yep", "yeah", "ok", "okay", "sure", "go ahead", "do it", "go", "push it", "merge it")
YES_TTL = 600


def harness_pid() -> int:
    """Pid of the nearest `claude` or `codex` ancestor (a hook's `sh` is skipped by name); 0 when there is none."""
    pid = os.getppid()
    for _ in range(12):
        try:
            out = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True,
                                 timeout=5).stdout.split(None, 1)
            ppid, comm = int(out[0]), os.path.basename(out[1].strip())
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            return 0
        if comm in ("claude", "codex"):
            return pid
        if ppid <= 1:
            return 0
        pid = ppid
    return 0


def _slot(kind: str, session: str) -> Path | None:
    return store_root() / "git-rules" / kind / f"{session}.json" if session else None


def _put(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    os.replace(tmp, path)


def _live(path: Path | None, key: str | None = None) -> dict:
    """The record at `path` when it is fresh, bound to this harness and (when given) holds `key`; else {}."""
    rec = sup_state.read_json(path, {}) if path else {}
    ok = rec.get("ancestor") == harness_pid() != 0 and time.time() - rec.get("ts", 0) < YES_TTL
    return rec if ok and (key is None or rec.get("key") == key) else {}


def park(session: str, key: str, refs: tuple = ()) -> str:
    """Record the action `key` (and the branches and tags it pushes: `refs`) as waiting for the owner's yes. "" when
    parked; else why not, with nothing written. A question an unrelated prompt marked `stale` does not block."""
    p, pid = _slot("pending", session), harness_pid()
    if not p or not pid or no_owner():
        return "no owner can answer in this session"
    live = _live(p)
    if live and live["key"] != key and not live.get("stale"):
        return "another question is pending: the owner has not answered it yet"
    _put(p, {"key": key, "ancestor": pid, "ts": time.time(), "refs": [r for r in refs if r]})
    return ""


def yes(op: str, session: str, key: str) -> bool:
    """`peek`: a fresh one-use yes for `key` exists for this session and harness. `take`: the same, and it is used up."""
    p = _slot("yes", session)
    if not _live(p, key):
        return False
    if op == "take":
        try:
            p.unlink()
        except FileNotFoundError:  # two racing takes: only the one that removes the file wins
            return False
    return True


YES_FILLER = {"push", "merge", "it", "the", "to", "release", "please"}
REF_TTL = 1800  # a yes that names the parked ref counts this long, whatever was said in between


def _yes_ref(prompt: str, refs: list) -> bool | None:
    """None: not a yes. False: a plain yes. True: a yes that names a ref of the parked action (`1.28.0` = tag `v1.28.0`).
    A yes is one line of at most 80 characters: a yes word, then only filler words and refs of the parked action."""
    if "\n" in prompt.strip() or len(prompt) > 80:
        return None
    words = [w for w in (w.strip(",.!").lower() for w in prompt.split()) if w]
    n = 2 if " ".join(words[:2]) in YES_WORDS else 1
    if not words or " ".join(words[:n]) not in YES_WORDS:
        return None
    names = {x.lower() for r in refs for x in (r, r[1:] if re.match(r"v\d", r) else r)} - YES_FILLER - set(YES_WORDS)
    rest = words[n:]
    if any(w not in YES_FILLER and w not in names for w in rest):
        return None
    return any(w in names for w in rest)


def answer(prompt: str, session: str) -> list[str]:
    """UserPromptSubmit: a yes (see `_yes_ref`) turns the parked action into a one-use yes. A plain yes counts only
    when no other owner prompt came since the park; a yes naming a ref of the action counts for REF_TTL. Any other
    owner prompt marks the entry `stale` (not the last question) and keeps it. A plain yes on a stale entry releases
    nothing and returns a "Parked:" line for the agent. A `<task-notification>` prompt leaves everything alone."""
    p = _slot("pending", session)
    if not p or prompt.lstrip().startswith("<task-notification>"):
        return []
    _slot("yes", session).unlink(missing_ok=True)  # an owner prompt uses up an earlier yes
    rec = sup_state.read_json(p, {}) if p.is_file() else {}
    if not rec:
        return []
    age = time.time() - rec.get("ts", 0)
    if no_owner() or rec.get("ancestor") != harness_pid() or not harness_pid() or age >= REF_TTL:
        p.unlink(missing_ok=True)
        return []
    named = _yes_ref(prompt, rec.get("refs", []))
    if named is None:
        if re.match(r"(no|nope|don't|dont|stop|wait|cancel)\b", prompt.strip().lower()):  # an explicit no ends the question
            p.unlink(missing_ok=True)
        else:
            _put(p, {**rec, "stale": True})
        return []
    if not named and rec.get("stale"):
        return [f"Parked: the owner said yes without naming the parked action ({rec.get('key', '?')}) after another "
                "message; issue it again and repeat the 'Needs you:' line"]
    if not named and age >= YES_TTL:
        p.unlink(missing_ok=True)
        return []
    p.unlink(missing_ok=True)
    _put(_slot("yes", session), {**rec, "ts": time.time()})
    return [f"Recorded: one-use yes for {rec.get('key', '?')}"]


def from_prompt(prompt: str, cwd, env=os.environ) -> list[str]:
    """The typed-message path (D1a): records only a prompt made of grant phrases alone, one per line, with no `<`
    (no notification or teammate wrapper), in an interactive session the owner types in, for scopes of the cwd's repo.
    Anything else records nothing and returns []."""
    if no_owner(env):
        return []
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
        if m.group(1) == "decide for":
            changes.append((kind, name, None, "decide"))
        elif m.group(2):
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
        path = store_root() / key / f"{kind}-{name}.json"
        rec = sup_state.read_json(path, {})
        if not rec:
            if out["level"] is None and path.exists():  # it may have held `strict`: never read a level past it
                out["level"] = "strict"
                out["from"].append(f"level: {label(kind, name)} (unreadable record)")
            continue
        if not merge_set and kind != "profile" and isinstance(rec.get("merge"), bool):
            out["merge"], merge_set = rec["merge"], True
            out["from"].append(f"merge: {label(kind, name)}")
        if out["level"] is None and rec.get("level") in LEVELS:
            out["level"] = rec["level"]
            out["from"].append(f"level: {label(kind, name)}")
    return out


def owner_started(cwd, task: str | None) -> bool:
    """True when the owner started a run of `task`: it sits in an open pack of a supervisor profile whose hub is this
    repo, or a run guard armed for it is not DONE (armed())."""
    if not task:
        return False
    try:
        key, _root = _where(cwd)
    except GrantError:
        return False
    return any(task in p.get("tasks", []) and p.get("state") != "closed" for p in _packs(key)) or armed(key, task)


def level(cwd, task: str | None = None, pack: str | None = None, profile: str | None = None) -> str:
    """The supervisor's autonomy level for a task (effective(): task over pack over profile). None set: `decide` for an
    owner-started run (owner_started()), else `strict`. Any error reads `strict`, so a broken store never widens what
    the tick may decide. Bounded by the git timeouts of _git."""
    try:
        found = effective(cwd, task, pack, profile)["level"]
        if found in LEVELS:
            return found
        return "decide" if owner_started(cwd, task) else "strict"
    except Exception:  # noqa: BLE001 - fail to strict, whatever went wrong
        return "strict"


# ---- shared matchers -----------------------------------------------------------------

def _norm(text: str) -> str:
    return " ".join(text.lower().split()).strip(" .*_`")  # markup too: `**Owner only:** merge, push`


GENERIC_DATA_LOSS = "anything that loses data"
# Owner acts the tools refuse to every agent, the supervisor included: a spent review gate (`at peer cap` is the
# agent's only way past it), a new gate (`--new-gate` takes the owner's reason), a provider login, `at peer disable`,
# and a task past its token budget. No task's `Owner only:` line names them, yet nobody else can clear them, so every
# line carries them: a run at any autonomy level stops and escalates on them instead of parking without a word.
TOOL_OWNER_ITEMS = ("review cap", "new gate", "provider login", "peer disable", "token budget")
# The owner's by default in every armed run, whether or not the task's `Owner only:` line names them.
OWNER_CLASSES = ("scope", "acceptance", "security", "money", "legal", "data-loss", "release", "deploy", "credentials",
                 "external")
# The default line of agents-core:unattended-run, for a task whose `### Unattended run` section names no `Owner only:`
# line (sup_ask.owner_only_line): the classes above; `data-loss` only through the generic item, which needs a path.
DEFAULT_OWNER_ONLY = ("Owner only: code-repo merge (unless granted), "
                      + ", ".join(x for x in OWNER_CLASSES if x != "data-loss") + ", anything that loses data or evidence")


def owner_acts(owner_rules_gates: bool, cap_reached: bool) -> list[str]:
    """The TOOL_OWNER_ITEMS an armed run may stop on (hooks/run-guard.sh): `review cap` only when the run state says no
    further gate is given (`Note: review cap reached:`), `new gate` only when `owner_rules_gates` (level strict); at
    level decide or full the run rules it itself."""
    return [x for x in TOOL_OWNER_ITEMS
            if (x != "review cap" or cap_reached) and (x != "new gate" or owner_rules_gates)]


def armed_owner_match(reason: str, owner_only_lines: list[str], acts: list[str], classes: tuple = OWNER_CLASSES) -> bool:
    """owner_only_match for the Stop hook of an armed run: a whole item of a task's `Owner only:` line, one of `acts`
    (owner_acts) or one of `classes` (`data-loss` only as `data-loss: <path or command>`)."""
    r = _norm(reason)
    for item in (*classes, *acts):
        if (r == item and item != "data-loss") or (r.startswith(item + ":") and r[len(item) + 1:].strip()):
            return True
    return any(owner_only_match(reason, line, tool_items=False) for line in owner_only_lines if line.strip())


def owner_only_match(reason: str, owner_only_line: str, tool_items: bool = True) -> bool:
    """True when `reason` is a whole comma- or semicolon-separated item of the `Owner only:` line or of
    TOOL_OWNER_ITEMS (alone, or followed by `:` and details), compared after normalising case and spaces; never a
    substring. The generic item "anything that loses data or evidence" matches only a reason `data-loss: <path or
    command>`."""
    line = re.sub(r"^\W*owner only\W*:", "", owner_only_line.strip(), flags=re.I)
    items = [_norm(x) for x in re.split(r"[,;]", line) if _norm(x)]
    items += TOOL_OWNER_ITEMS if tool_items else ()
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
    """`grants.py prompt <cwd> [<session>]`: hooks/owner-grant.sh; the prompt on stdin, one recorded line per grant on
    stdout. `grants.py park <session> <key> [<ref>...]` and `yes peek|take <session> <key>`: hooks/block-dangerous-git.sh (exit 0 = done; park prints why not)."""
    if argv[:1] == ["park"] and len(argv) >= 3:
        why = park(argv[1], argv[2], tuple(argv[3:]))
        print(why)
        return 1 if why else 0
    if argv[:1] == ["yes"] and len(argv) == 4 and argv[1] in ("peek", "take"):
        return 0 if yes(argv[1], argv[2], argv[3]) else 1
    if argv[:1] != ["prompt"] or len(argv) not in (2, 3):
        print("usage: grants.py prompt <cwd> [<session>] (prompt on stdin) | park <session> <key> [<ref>...] | yes peek|take <session> <key>", file=sys.stderr)
        return 2
    text = sys.stdin.read(4000)
    lines = answer(text, argv[2]) if len(argv) == 3 else []
    lines += from_prompt(text, argv[1])
    print("\n".join(lines))
    return 0 if lines else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
