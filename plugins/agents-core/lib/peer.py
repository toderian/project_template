"""`at peer` — a read-only second opinion from the other agent CLI, or, by the owner's request, its implementer.

A session running in Claude Code can ask Codex to review, and the reverse, when this checkout has
opted in: `git config agents.peers "<cli>[:<model>[:<effort>]] ..."` (local git config, so per repo and never
committed — the peer's provider receives the brief and every file the peer reads). The peer never
edits: Codex runs inside its read-only sandbox, Claude receives only file-inspection
tools. The dispatch itself is `task_run.Harness`, the same code `at task run` uses;
A model or effort that neither the call nor `agents.peers` sets comes from the model policy
(`at models resolve <role> --provider <cli>`).

Exit codes of `at peer run` / `at peer status`: 0 a reply was saved (whatever its verdict) or a peer
is available; 3 no peer available, with one reason line; 2 usage error. A caller treats 3 as "go on
without the peer", never as a failed review, unless this checkout set `agents.peerRequired=true`
(`at peer enable <cli> --required`): then a review run that gets 3 also prints a `PARKED` line with a
retry time and notifies the owner once; the caller holds only that push and goes on with other work.
`agents.peerRequired=warn` (the default where a peer is listed) prints a `WARN` line instead. When the
calling CLI is the only one listed, a reviewer run uses a fresh read-only session of that CLI (self-peer).
4 a reply was saved but its findings count disagrees with its lines (no stamp). A run without a verdict is never
counted, and a failure is classed `credits`, `policy`, `login` or `timeout` (`peer: failure class:` line and
<git-common-dir>/agents/peer-failure.json).

The push stamp is written in two states only: a reviewer reply that is a clean PASS, or `at peer cap`
after the budget is spent and every open finding is filed as a follow-up task (FAIL-AT-CAP). In a required
checkout a reviewer run counts toward its push gate (<git-common-dir>/agents/peer-gates/): three saved
replies, the first review and two re-runs. A dispatch that saves no reply uses no run. A push of the
reviewed branch does not start a new budget; the reviewed commit reaching a protected branch does, and
so does the owner's `--new-gate` reason. A run at level decide or full (grants.level, task read from the run
folder of `--out`) opens a new gate by itself when the merge base moved since the spent gate (`auto: base moved to
<sha>`), with the open findings added to its brief. It is worth one dispatch, whatever comes back; the push gate's
`auto_gates` policy key sets how many a task gets. A refusal after that is noted in the run's state.md.

`oc-glm` (GLM through OpenCode) may be listed too, but it is advisory only: a plain review never picks it, it
never satisfies a review gate or provider, and it never stamps. `at peer run --advisory` runs the listed advisory
peer as an extra opinion, outside every gate.

`--role implementer` is the one writable role. It ignores `agents.peers`: it runs only when the run
state named by `--state` carries `implementer: <cli>`, a line the orchestrator writes when the owner
asked for that CLI to implement this run, never on its own judgement. The peer edits the working tree
and must not commit; the caller reviews and commits. Exit 6: the implementer moved HEAD.

Python 3 stdlib only. Imported by lib/at.py; do not run directly.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import grants  # lib/grants.py, next to this file
import model_policy  # lib/model_policy.py, next to this file
import review_policy
import task_objective
import task_run  # lib/task_run.py, next to this file

CLIS = ("claude", "codex", task_run.GLM_CLI)
GATE_CLIS = ("claude", "codex")  # may review a gate, satisfy a provider and stamp; any other CLI is an advisory extra
IMPLEMENTER = "implementer"  # the writable role; gated by the run state, not by agents.peers
ROLES = ("reviewer", "plan-critic", "security-auditor", IMPLEMENTER)
CONFIG_KEY = "agents.peers"
REQUIRED_KEY = "agents.peerRequired"  # true|false|warn, read as a string: see mode()
DEPTH_ENV = "AT_PEER_DEPTH"  # set on the peer process; a peer never starts a peer of its own
UNAVAILABLE = 3
MISMATCH = 4  # reply saved, but its findings header and the parsed lines disagree: no stamp
CAPPED = 5  # required checkout: a --rerun after the gate's first review and GATE_RERUNS re-runs
RETRY_NOW = 7  # required gate: the first no-reply (timeout); retry at once with a longer --timeout, no park
MOVED_HEAD = 6  # the implementer committed or moved HEAD; its reply is saved, the caller inspects
# Read from the provider CLI's last output, never from the whole stream: it can echo the brief.
FAILURE_HINTS = (
    ("credits", ("credit balance", "insufficient credit", "out of credits", "insufficient_quota",
                 "exceeded your current quota", "billing hard limit", "payment required")),
    ("policy", ("usage policy", "content policy", "content_policy", "cyber_policy", "violates our", "flagged for",
                "flagged as")),
    ("login", ("not logged in", "login required", "unauthorized", "authentication", "please run /login")),
)
PARK_RETRY = 3600  # seconds until a required review that found no peer is tried again
PARK_ASK = 24 * 3600  # parked this long, the owner decides: keep waiting, or switch the checkout to warn
VERDICTLESS_FREE = 2  # replies without a verdict a push gate forgives; the next one counts
GATE_RERUNS = 2  # peer-check.md "Push stamp in a required checkout": at most two runs after the first
SCOPE_FENCE = "Scope fence: read-only; do not edit files, commit, or start agents.\n\n"
IMPLEMENTER_FENCE = ("Scope fence: edit only the files the brief allows; do not commit, push, reset, stash, "
                     "or start agents. The caller reviews and commits your work.\n\n")
IMPLEMENTER_TIMEOUT = 3600
IMPLEMENTER_RUNS = 3  # first run + two fix rounds per phase; more only when the phase allowance grants it
UNCOUNTED = ("NEEDS_CONTEXT", "BLOCKED")  # replies that did no implementer work do not count
# `## Verdict: PASS`, `## Plan verdict: REVISE`, `## Architecture verdict: PROCEED` ...
ANY_VERDICT_RE = re.compile(r"^\s*(?:#+\s*)?(?:\w+ )?[Vv]erdict:\s*([A-Z_]+)\b", re.M)


def _git_config(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), "config", *args], capture_output=True, text=True, check=False)


def parse_entries(value: str) -> tuple[list[tuple[str, str | None, str | None]], list[str]]:
    """`"codex:gpt-x:high claude"` -> ([("codex", "gpt-x", "high"), ("claude", None, None)], unknown).

    Model and effort are the defaults for that peer; `codex::high` sets an effort and no model.
    """
    entries, unknown = [], []
    for word in value.replace(",", " ").split():
        parts = word.split(":")
        cli, model, effort = (parts + ["", ""])[:3]
        if cli in CLIS and len(parts) <= 3:  # `codex:m::low` would store the effort ":low"
            entries.append((cli, model or None, effort or None))
        else:
            unknown.append(word)
    return entries, unknown


def configured(repo: Path) -> list[tuple[str, str | None, str | None]]:
    return parse_entries(checkout_config(repo, CONFIG_KEY))[0]


def checkout_config(repo: Path, key: str, *options: str) -> str:
    proc = _git_config(repo, "--show-scope", *options, "--get", key)
    scope, _, value = proc.stdout.rstrip("\n").partition("\t")
    return value if proc.returncode == 0 and scope in ("local", "worktree") else ""


def mode(repo: Path) -> str:
    """`block` (a gate needs the peer), `warn` (a missing peer review is reported, never refused) or `off`.

    `agents.peerRequired` is read as a string, never `--type=bool`, which rejects `warn`. Unset means `warn`
    where this checkout lists a peer and `off` where it lists none. A value nobody wrote on purpose reads as
    `block`: a typo must not open the gate."""
    value = checkout_config(repo, REQUIRED_KEY).strip().lower()
    if not value:
        return "warn" if configured(repo) else "off"
    if value in ("false", "0", "no", "off"):
        return "off"
    return "warn" if value == "warn" else "block"


def required(repo: Path) -> bool:
    return mode(repo) == "block"


def _git_out(repo: Path, *a: str) -> str | None:
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=False)
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None


def head_sha(repo: Path) -> str | None:
    return _git_out(repo, "rev-parse", "HEAD")


def patch_id(repo: Path, sha: str = "HEAD") -> str | None:
    """Id of the branch diff against the protected branch; block-dangerous-git.sh computes the same one."""
    base = _merge_base(repo, sha)
    return _diff_patch_id(repo, base, sha) if base else None


def _merge_base(repo: Path, sha: str = "HEAD") -> str | None:
    names = (_git_config(repo, "--get", "agents.protectedBranches").stdout.strip() or "main master develop").split()
    for name in names:
        for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"):  # local only, no network
            if base := _git_out(repo, "merge-base", ref, sha):
                return base
    return None


def _diff_patch_id(repo: Path, base: str, tip: str) -> str | None:
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--end-of-options", base, tip, "--", ":/",
                           ":(top,exclude)docs/tasks_manager/"], capture_output=True, check=False)
    pid = subprocess.run(["git", "-C", str(repo), "patch-id", "--verbatim"], input=diff.stdout,
                         capture_output=True, check=False).stdout.decode().split()
    return pid[0] if diff.returncode == 0 and pid else None  # empty diff: no patch stamp


def stamp_ok(repo: Path, sha: str, base: str) -> bool:
    """The push gate's review stamp, read the way block-dangerous-git.sh `require_review` reads it, for commit `sha`
    of a PR whose base branch is `base`: a stamp named <sha>; or patch-<id> of the diff from the merge-base with
    origin/<base> (else the local <base>); or a stamped first-parent ancestor (10 back at most) after which only
    docs/tasks_manager/ changed. `sha` must already be in this checkout (the caller fetches it). Never writes."""
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    if not common or not re.fullmatch(r"[0-9a-f]{40}", sha or "") or not _git_out(repo, "rev-parse", "-q", "--verify",
                                                                                  f"{sha}^{{commit}}"):
        return False
    stamps = (repo / common) / "agents" / "peer-reviewed"
    if (stamps / sha).exists():
        return True
    for ref in (f"refs/remotes/origin/{base}", f"refs/heads/{base}"):
        mb = _git_out(repo, "merge-base", ref, sha)
        if mb:
            pid = _diff_patch_id(repo, mb, sha)
            if pid and (stamps / f"patch-{pid}").exists():
                return True
            break
    cur = sha
    for _ in range(10):
        cur = _git_out(repo, "rev-parse", "--verify", "-q", f"{cur}^1")
        if not cur:
            return False
        if (stamps / cur).exists():
            files = _git_out(repo, "diff", "--no-renames", "--no-relative", "--name-only", cur, sha)
            return bool(files) and all(f.startswith("docs/tasks_manager/") for f in files.splitlines())
    return False


def stamp_reviewed(repo: Path, sha: str | None, note: str = "") -> str | None:
    """Record the reviewed commit, and its diff's patch id, under <git-common-dir>/agents/peer-reviewed/; the push hook reads them."""
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    if not sha or not common:
        return None
    pid = patch_id(repo, sha)
    for name in (sha, f"patch-{pid}" if pid else None):
        if name:
            stamp = (repo / common) / "agents" / "peer-reviewed" / name  # an absolute `common` wins over `repo`
            stamp.parent.mkdir(parents=True, exist_ok=True)
            stamp.write_text(f"{task_run.now_iso()}{' ' + note if note else ''}\n", encoding="utf-8")
    return sha


class GateError(Exception):
    pass


def _gate_store(repo: Path, args) -> tuple[Path, str, str, str]:
    """(<store>/<identity>, remote, target, remote tip or "-") of the push gate a review of this checkout belongs to."""
    branch = _git_out(repo, "symbolic-ref", "--short", "-q", "HEAD")
    if not branch and not args.target:
        raise GateError("detached HEAD: supply --target <destination-branch> to identify its push gate")
    target = args.target or branch
    if not _git_out(repo, "check-ref-format", "--branch", target):
        raise GateError(f"invalid push destination {target!r}")
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    if not common:
        raise GateError("push gate needs a Git checkout")
    remote = getattr(args, "remote", None) or _git_config(repo, "--get", f"branch.{target}.remote").stdout.strip() or "origin"
    tip = _git_out(repo, "rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{target}") or "-"
    store = repo / common / "agents" / "peer-gates"
    store.mkdir(parents=True, exist_ok=True)
    return store / hashlib.sha256(f"{remote}/{target}".encode()).hexdigest(), remote, target, tip


def _history(base: Path, target: str) -> list:
    counter = base.with_suffix(".json")
    history = json.loads(counter.read_text()) if counter.exists() else []
    if not isinstance(history, list):
        raise ValueError("invalid push history")
    if not history:
        legacy = base.parent / target.replace("/", "%2F")
        if legacy.is_file():
            old_tip, runs = legacy.read_text().split()
            history.append(dict(remote_tip=old_tip, runs=int(runs), reason="imported legacy push gate"))
    return history


def _is_ancestor(repo: Path, old: str, new: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", "--end-of-options", old, new],
                          capture_output=True).returncode == 0


def _delivered(repo: Path, remote: str, head: str | None) -> bool:
    """The reviewed commit is on a protected branch of the remote (or its default branch): that work was merged, so
    the next review belongs to new work. A push of the feature branch itself is not delivery."""
    if not head:
        return False
    patterns = (_git_config(repo, "--get", "agents.protectedBranches").stdout.strip() or "main master develop").split()
    prefix = f"refs/remotes/{remote}/"
    for name in (_git_out(repo, "for-each-ref", "--format=%(refname)", prefix.rstrip("/")) or "").splitlines():
        short = name[len(prefix):]
        if (short == "HEAD" or any(fnmatch.fnmatchcase(short, p) for p in patterns)) and _is_ancestor(repo, head, name):
            return True
    return False


def _run_task(out: str | None) -> tuple[Path, str] | None:
    """(ledger checkout, task or plan slug) of the run folder that holds `out`."""
    if not out:
        return None
    parts = Path(out).resolve().parts
    for folder in RUN_FOLDERS:
        want = tuple(folder.split("/"))
        for i in range(1, len(parts) - len(want) - 1):
            if parts[i:i + len(want)] == want:
                return Path(*parts[:i]), parts[i + len(want)]
    return None


def _auto_count(store: Path, history: list, task: str, kind: str) -> int:
    """Auto gates of this kind (push, final) already used: the larger of this branch's since its last other gate and
    this task's on any branch, so neither another `--out` folder nor another branch name buys more."""
    auto = lambda row: str(row.get("reason", "")).startswith("auto: ")
    here = 0
    for row in reversed(history):
        if not auto(row):
            break
        here += row.get("kind", "push") == kind
    everywhere = 0
    for path in store.glob("*.json"):
        with contextlib.suppress(OSError, ValueError, AttributeError, TypeError):
            everywhere += sum(row.get("task") == task and row.get("kind", "push") == kind and auto(row)
                              for row in json.loads(path.read_text()))
    return max(here, everywhere)


def _auto_limit(repo: Path, base: str, caller_cli: str | None, kind: str) -> int:
    """`auto_gates` of this gate kind (unset: the push gate's, so a policy may set it once), the stricter of the trusted
    base and HEAD; an unreadable policy allows none."""
    def read(rev: str) -> int:
        got = review_policy.resolve(repo, code_rev=rev, gate=kind, caller=caller_cli)
        if not any("auto_gates" in source for source in got["sources"]):
            got = review_policy.resolve(repo, code_rev=rev, gate="push", caller=caller_cli)
        return got["auto_gates"]

    try:
        return min(read(rev) for rev in (base, "HEAD"))
    except review_policy.PolicyError:
        return 0


def _edit_state(args, found: tuple[Path, str], edit) -> bool:
    """Rewrite the run state with `edit(text)` under the lock `at task run-state set` holds. False when there is none."""
    lock = contextlib.nullcontext
    if scripts := getattr(args, "tasks_scripts", None):  # without agents-tasks there is no other writer
        sys.path.insert(0, str(scripts))
        from task_state import locked as lock  # noqa: E402  (agents-tasks skill script)
    for folder in RUN_FOLDERS:
        state = found[0] / folder / found[1] / "state.md"
        with contextlib.suppress(OSError, UnicodeDecodeError), lock(state):
            state.write_text(edit(state.read_text(encoding="utf-8")), encoding="utf-8")
            return True
    return False


def _note_cap(args, found: tuple[Path, str], why: str) -> bool:
    """Append `Note: review cap reached: <kind> (<why>)` to the run state: the run guard reads it."""
    line = f"Note: review cap reached: {getattr(args, 'gate', None) or 'push'} ({why})"
    return _edit_state(args, found, lambda text: f"{text.rstrip()}\n{line}\n")


def _retire_cap(args, found: tuple[Path, str], kind: str) -> None:
    """A gate of this kind opened: its earlier cap notes read `passed`, which the run guard does not accept."""
    _edit_state(args, found, lambda text: re.sub(rf"(?m)^(Note: review cap )reached(: {kind} \()", r"\1passed\2", text))


@contextlib.contextmanager
def push_reservation(repo: Path, args, fix_cap=GATE_RERUNS):
    """Own the push gate across one dispatch and yield `saved(reviewed_sha, still_open, verdict)`, which the caller
    invokes once a reply came back: a reply with a verdict counts the run (and a new gate); a gate forgives
    VERDICTLESS_FREE replies without one. The kernel drops the lock on death, so a killed dispatch uses no run. An auto gate is the exception: it is recorded before its one dispatch, so
    no outcome buys a second (`saved.single`, with the spent gate's open findings in `saved.carried`)."""
    base, remote, target, tip = _gate_store(repo, args)
    counter = base.with_suffix(".json")
    with base.with_suffix(".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise GateError(f"review already in progress for {remote}/{target}; wait for its result") from None

        opened = None  # (run, kind) whose cap notes retire once a new row is on disk

        def store() -> None:
            if opened:
                _retire_cap(args, *opened)
            with tempfile.NamedTemporaryFile(mode="w", dir=base.parent, delete=False) as handle:
                json.dump(history, handle)
            Path(handle.name).replace(counter)

        # One lock for the whole store, from the auto-gate count to its record: two branches of one task open one gate.
        whole = (base.parent / "store.lock").open("a")
        try:
            fcntl.flock(whole, fcntl.LOCK_EX)
            history = _history(base, target)
            row = history[-1] if history else {}
            reason = args.new_gate
            # A bookkeeping-only SHA change is still the same scope. Git's immutable
            # tree entries cover all files, modes and binary contents without reading blobs.
            tree = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-rz", "HEAD"]).split(b"\0")
            content = hashlib.sha256(b"\0".join(line for line in tree if b"\tdocs/tasks_manager/" not in line)).hexdigest()
            if reason and (not reason.strip() or row.get("content") == content or row.get("head") == head_sha(repo)):
                raise GateError("a new scope needs changed reviewed content and an owner's reason")
            merged = bool(row) and _delivered(repo, remote, row.get("head"))
            auto, carried = None, []
            now_base = _merge_base(repo)
            found = _run_task(getattr(args, "out", None))
            kind = getattr(args, "gate", None) or "push"
            spent_auto = bool(row.get("single")) and not reason and not merged  # an auto gate holds one dispatch
            single = spent_auto and row.get("kind", "push") == kind  # ... and the other kind may still open its own
            if not reason and not merged and (spent_auto or row.get("runs", 0) >= fix_cap + 1):
                limit = _auto_limit(repo, now_base or "HEAD", caller(getattr(args, "from_cli", None)), kind) if found else 0
                used = _auto_count(base.parent, history, found[1], kind) if found else 0
                why = ("auto gate used" if single else "auto gates off" if not limit
                       else "auto gate used" if used >= limit else "no recorded base" if not row.get("base")
                       else "base not moved" if not now_base or now_base == row["base"]
                       or not _is_ancestor(repo, row["base"], now_base)
                       else "content unchanged" if row.get("content") == content
                       else "strict run" if grants.level(*found) not in ("decide", "full") else None)
                if why is None:
                    auto, carried = f"auto: base moved to {now_base[:9]}", row.get("open", [])
                else:
                    if found and kind not in row.get("noted", []) and _note_cap(args, found, why):
                        row["noted"] = [*row.get("noted", []), kind]
                        store()
                    spent = "used its one automatic dispatch" if single else f"already had {row['runs']} peer runs"
                    raise GateError(f"this push gate {spent}. File each open finding as a follow-up task, then "
                                    "`at peer cap --report <last reply> --followup <ID>...` writes the stamp; new work "
                                    "needs the owner's `--new-gate` reason")
            if reason or auto or not row or merged:
                previous = row
                row = dict(remote_tip=tip, runs=0, target=f"{remote}/{target}",
                           reason=reason or auto or ("reviewed work merged" if history else "first review"))
                history.append(row)
                opened = (found, kind) if found else None
                if auto:  # recorded now: the dispatch is spent even when nothing comes back
                    row.update(task=found[1], kind=kind, single=True, open=carried, base=now_base,
                               head=previous.get("head"), content=previous.get("content"))
                    store()
                    print(f"peer: new push gate ({auto}), one dispatch")
            single = bool(row.get("single"))
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError(f"unreadable push budget in {counter}; inspect the saved history: {exc}") from exc
        finally:
            whole.close()
        allowed = 1 if single else fix_cap + 1
        print(f"peer: run {row['runs'] + 1} of {allowed} in this push gate")

        def saved(reviewed: str | None, still_open: tuple = (), verdict: bool = True) -> int | None:
            """Runs left in the gate, or None when this reply was not counted."""
            if not verdict and row.get("verdictless", 0) < VERDICTLESS_FREE:
                row["verdictless"] = row.get("verdictless", 0) + 1
                store()
                return None
            row["runs"] += 1
            row["head"] = reviewed or head_sha(repo)
            row["content"] = content
            row["base"] = _merge_base(repo, row["head"])
            row["open"] = list(still_open) if verdict or still_open else row.get("open", [])
            store()
            return allowed - row["runs"]

        saved.carried, saved.single = carried, single
        yield saved


def caller(from_arg: str | None) -> str | None:
    """Which CLI is asking: the flag, else Claude Code's own marker in the environment."""
    return from_arg or ("claude" if os.environ.get("CLAUDECODE") else None)


def pick(repo: Path, from_arg: str | None, allow_self: bool = False,
         advisory: bool = False) -> tuple[tuple[str, str | None, str | None] | None, str]:
    """((cli, model, effort), "") for the peer to use, or (None, reason). A gate-capable CLI (GATE_CLIS) unless
    `advisory`, which picks only an advisory one: the two never stand in for each other.

    allow_self: when the caller is the only CLI listed, a fresh read-only session of that same CLI stands in
    (self-peer). It satisfies only the generic `peer` provider, never a provider named in a review policy."""
    if os.environ.get(DEPTH_ENV):
        return None, "this session is itself a peer check"
    entries = configured(repo)
    if not entries:
        return None, f"not enabled for this checkout; run: at peer enable <{'|'.join(CLIS)}>"
    who = caller(from_arg)
    # filter by kind first: an advisory CLI in the list is not "another reviewer", so it must not hide the self-peer
    pool = [e for e in entries if (e[0] not in GATE_CLIS) == advisory]
    others = [e for e in pool if e[0] != who] or (pool[:1] if allow_self and not advisory else [])
    if not others:
        if advisory:
            return None, f"{CONFIG_KEY} lists no advisory peer (oc-glm)"
        if not pool:
            return None, f"{CONFIG_KEY} lists no review peer (claude or codex); oc-glm is advisory only"
        return None, f"{CONFIG_KEY} lists only {who}, the calling CLI"
    if not shutil.which(others[0][0]):
        return None, f"{others[0][0]} is not on PATH"
    return others[0], ""


def describe(model: str | None, effort: str | None, cyber: str | None = None) -> str:
    return f"model {model or 'default'}, effort {effort or 'default'}" + (f", cyber {cyber}" if cyber else "")


def _defaults(repo: Path, role: str, cli: str, model: str | None,
              effort: str | None) -> tuple[str | None, str | None, str | None]:
    """(model, effort, cyber program) as the dispatch will run them: the model policy fills what the call and the
    peer setting leave unset; Codex names a cyber program only when the policy sets `codex_cyber`."""
    policy = model_policy.load(repo)
    got = model_policy.resolve(role, cli, policy=policy)
    return model or got["model"], effort or got["effort"], model_policy.codex_cyber(policy=policy) if cli == "codex" else None


def doctor_findings(repo: Path) -> list[tuple[str, str]]:
    """One line per CLI this checkout lists as a peer; nothing when the feature is off."""
    return [("OK", f"peer check: {cli} is on PATH") if shutil.which(cli) else
            ("WARN", f"peer check: {CONFIG_KEY} lists {cli}, which is not on PATH; "
                     f"install it or run `at peer disable`")
            for cli, _, _ in configured(repo)]


def _park_file(repo: Path) -> Path | None:
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    return (repo / common) / "agents" / "peer-parked.json" if common else None


def classify(reason: str, output: str = "") -> str | None:
    """`credits`, `policy`, `login`, `timeout` or None (unknown, or transient such as a rate limit)."""
    if "no reply within" in reason or re.search(r"exited -\d", reason):
        return "timeout"
    text = f"{output}\n{reason}".casefold()
    return next((name for name, keys in FAILURE_HINTS if any(key in text for key in keys)), None)


def _last_output(proc: subprocess.CompletedProcess) -> str:
    """The end of a failed CLI's streams; a Claude JSON reply gives its `result` text."""
    out = proc.stdout or ""
    with contextlib.suppress(ValueError, AttributeError, TypeError):
        out = str(json.loads(out).get("result", ""))
    return "\n".join(line for text in (out, proc.stderr or "") for line in text.strip().splitlines()[-5:])


def _notify(repo: Path, core_root: Path, title: str, body: str) -> None:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run([str(core_root / "bin" / "at"), "notify", title], input=body, text=True, cwd=str(repo),
                       capture_output=True, timeout=60, check=False)


def _park(repo: Path, reason: str, core_root: Path, cause: str | None = None) -> tuple[float, float, bool]:
    """A required review found no peer: keep (since, retry_after, ask) in <git-common-dir>/agents/peer-parked.json
    and notify the owner once when the park begins and once when it reaches PARK_ASK. A `cause` of credits or policy,
    which a retry will not fix, is notified once too, however old the park. A saved reply removes it."""
    path, now = _park_file(repo), time.time()
    try:
        data = json.loads(path.read_text())
        since = now if data.get("notified") == "timeout" else float(data["since"])  # a first timeout is no park yet
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        data, since = {}, now
    ask = now - since >= PARK_ASK
    event = "ask" if ask else "parked"
    causes = data.get("causes", [])
    fresh = cause in ("credits", "policy") and cause not in causes
    if data.get("notified") != event or fresh:
        title = f"peer review parked: {repo.name}" if not ask else f"peer review parked for 24 h: {repo.name}"
        if fresh:
            title, causes = f"{title} ({cause})", [*causes, cause]
        body = (f"No peer answered a required review in {repo}: {' '.join(reason.split())}\n"
                + ("Decide: keep waiting, or switch this checkout to warn (git config agents.peerRequired warn).\n" if ask
                   else "The run holds only this push, retries every hour and goes on with other work.\n"))
        _notify(repo, core_root, title, body)
    if path:
        with contextlib.suppress(OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(dict(since=since, retry_after=now + PARK_RETRY, reason=reason, notified=event, causes=causes)))
    return since, now + PARK_RETRY, ask


def _no_gate(args) -> bool:
    """An advisory run or a phase review (a fan-out seat) gates no push: it never parks one and never ends a park."""
    return args.advisory or (args.role == "reviewer" and args.gate == "phase")


def _unavailable(reason: str, repo: Path, advisory: bool = False, core_root: Path | None = None,
                 cause: str | None = None, spent: bool = False) -> int:
    """`core_root` is passed by a review run only: a status call or an advisory run never parks. `spent`: this was an
    auto gate's one dispatch, so a rerun is refused and neither a retry nor a park is advised."""
    if mode(repo) == "warn" and not advisory:  # before the reason line: callers read the last line as the reason
        print(f"WARN: no peer review ({REQUIRED_KEY}=warn); a feature-branch push goes through. Say "
              "`peer review: skipped (<reason>)` in the PR description. Send no other reviewer in the peer's place.")
    cause = cause or (classify(reason) if core_root else None)
    if cause:
        print(f"peer: failure class: {cause}")
    if cause in ("credits", "policy"):  # a retry will not fix these: the owner's notice names them
        reason = f"{reason}; failure class: {cause}"
    print(f"peer: unavailable ({' '.join(reason.split())})")
    if spent:
        if cause in ("credits", "policy"):
            _notify(repo, core_root, f"peer review failed ({cause}): {repo.name}", f"{repo}: {' '.join(reason.split())}\n")
        print("BLOCKED: the automatic gate's one dispatch is used and brought no review. Do not run it again: file the "
              "open findings as follow-up tasks, then `at peer cap --report <last saved reply> --followup <ID>...`.")
        return UNAVAILABLE
    if required(repo) and not advisory:  # an advisory peer is never a gate
        if core_root is None:
            print(f"BLOCKED: peer review is required in this checkout ({REQUIRED_KEY}) and no peer is available; "
                  "fix the peer setup. Do not skip the gate.")
            return UNAVAILABLE
        if (late := re.search(r"no reply within (\d+)s", reason)) and (path := _park_file(repo)) and not path.exists():
            with contextlib.suppress(OSError):  # the marker is the gate's consecutive-timeout count; a saved reply removes it
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(dict(since=time.time(), retry_after=0, reason=reason, notified="timeout")))
                print(f"RETRY NOW: the peer timed out once; run the same command again now with "
                      f"`--timeout {2 * int(late.group(1))}`. A second no-reply parks the push.")
                return RETRY_NOW
        since, retry, ask = _park(repo, reason, core_root, cause)
        clock = lambda t: datetime.fromtimestamp(t).isoformat(timespec="minutes")
        print(f"PARKED: peer review is required in this checkout ({REQUIRED_KEY}) and no peer answered. Hold this "
              f"push only and finish the other work. Write `Parked: peer review, retry after {clock(retry)}` in the "
              "run state and run this command again then; the push goes once a stamp exists. The owner was notified. "
              "Do not skip the gate and do not run `at peer disable`."
              + (f" No peer since {clock(since)}: ask the owner whether to keep waiting or to switch this checkout "
                 f"to warn (`git config {REQUIRED_KEY} warn`)." if ask else ""))
    return UNAVAILABLE


def cmd_enable(args: argparse.Namespace, repo: Path) -> int:
    entries, unknown = parse_entries(" ".join(args.cli))
    if unknown or not entries:
        print(f"at peer enable: expected {' or '.join(CLIS)}, optionally as <cli>:<model>:<effort>; got "
              f"{' '.join(unknown) or 'nothing'}", file=sys.stderr)
        return 2
    missing = [cli for cli, _, _ in entries if not shutil.which(cli)]
    if missing:
        print(f"at peer enable: not on PATH: {', '.join(missing)}", file=sys.stderr)
        return 1
    value = " ".join(":".join([cli, model or "", effort or ""]).rstrip(":") for cli, model, effort in entries)
    proc = _git_config(repo, CONFIG_KEY, value)
    if proc.returncode != 0:
        print(f"at peer enable: git config failed: {proc.stderr.strip()}", file=sys.stderr)
        return 1
    names = ", ".join(cli for cli, _, _ in entries)
    if args.required:
        proc = _git_config(repo, REQUIRED_KEY, "true")
    else:
        proc = _git_config(repo, "--unset-all", REQUIRED_KEY)
    if args.required and proc.returncode != 0:
        print(f"at peer enable: git config failed: {proc.stderr.strip()}", file=sys.stderr)
        return 1
    print(f"peer checks enabled for this checkout only: {value}" + (" (required)" if args.required else ""))
    print(f"note: a peer check sends the brief and the files the peer reads to the provider of {names}")
    return 0


def cmd_disable(args: argparse.Namespace, repo: Path) -> int:
    _git_config(repo, "--unset-all", CONFIG_KEY)
    _git_config(repo, "--unset-all", REQUIRED_KEY)
    print("peer checks disabled for this checkout")
    return 0


def cmd_status(args: argparse.Namespace, repo: Path) -> int:
    peer, reason = pick(repo, args.from_cli, allow_self=True)
    if not peer:
        return _unavailable(reason, repo)
    who = caller(args.from_cli)
    print(f"peer: {peer[0]} ({describe(*_defaults(repo, 'reviewer', *peer))})" + (", self-peer" if peer[0] == who else "")
          + {"block": ", required", "warn": ", warn"}.get(mode(repo), ""))
    return 0


def state_front(text: str) -> dict[str, str] | None:
    """The run state's frontmatter as a dict; None unless it opens and closes with `---`."""
    if not text.startswith("---\n") or "\n---" not in text[3:]:
        return None
    lines = text[4:].split("\n---", 1)[0].splitlines()
    return {k.strip(): v.strip() for k, sep, v in (ln.partition(":") for ln in lines) if sep}


def implementer_peer(args: argparse.Namespace, repo: Path) -> tuple[tuple[str, str | None, str | None] | None, str, int]:
    """((cli, model, effort), "", 0) when the run state names the implementer; else (None, reason, exit code)."""
    if os.environ.get(DEPTH_ENV):
        return None, "this session is itself a peer", UNAVAILABLE
    if not args.state:
        return None, "--role implementer needs --state <_runs/<TASK-ID>/state.md>", 2
    try:
        text = Path(args.state).read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"cannot read --state: {exc}", 2
    cli = (state_front(text) or {}).get("implementer", "")
    if not cli:
        return None, (f"{args.state} has no `implementer: <cli>` line in its frontmatter; only the owner's request "
                      "for this run sets it"), 2
    if cli not in CLIS:
        return None, f"implementer: {cli} is not one of {', '.join(CLIS)}", 2
    if cli == caller(args.from_cli):
        return None, f"implementer: {cli} is the calling CLI; dispatch the native implementer instead", 2
    if not shutil.which(cli):
        return None, f"{cli} is not on PATH", UNAVAILABLE
    return next((e for e in configured(repo) if e[0] == cli), (cli, None, None)), "", 0


def implementer_checkout(state: Path, tasks_scripts: Path | None) -> tuple[Path | None, str, str]:
    """(code checkout, its branch, "") when it is on the run's `branch:`; else (None, "", reason)."""
    if not tasks_scripts or not (tasks_scripts / "task_brief.py").is_file():
        return None, "", "agents-tasks is not installed; --role implementer needs it to read the run state"
    sys.path.insert(0, str(tasks_scripts))
    import task_brief  # noqa: E402  (agents-tasks skill script)
    front = state_front(state.read_text(encoding="utf-8")) or {}  # implementer_peer already required it
    hub = _git_out(state.resolve().parent, "rev-parse", "--show-toplevel")
    if not hub:
        return None, "", f"{state} is not inside a git repository"
    code = task_brief.code_checkout(front, Path(hub)).resolve()
    want, seen = front.get("branch", ""), _git_out(code, "symbolic-ref", "-q", "--short", "HEAD") if code.is_dir() else None
    top = _git_out(code, "rev-parse", "--show-toplevel") if code.is_dir() else None
    if not top or Path(top).resolve() != code:  # a subdirectory of another repo is not a checkout
        problem = "is not a git repository"
    elif not seen:
        problem = "has a detached HEAD"
    elif want in ("", "unknown") or seen != want:
        problem = f"is on branch `{seen}`, but the run state says branch: `{want or '(missing)'}`"
    else:
        return code, seen, ""
    return None, "", f"code checkout {code} {problem}; fix: edit `branch:` in {state} to the code checkout's branch"


def implementer_cap(state: Path, phase: int) -> int:
    """Counted implementer runs a phase may use: the first run plus its repair allowance (task_objective), which an
    extension raises. A state without a readable objective keeps IMPLEMENTER_RUNS."""
    try:
        task = (state_front(state.read_text(encoding="utf-8")) or {}).get("task")
        hub = _git_out(state.resolve().parent, "rev-parse", "--show-toplevel")
        if not task or not hub:
            return IMPLEMENTER_RUNS
        cap, used = task_objective.allowance(Path(hub), task, f"phase-{phase}", review_policy.GATES["phase"])
    except (task_objective.ObjectiveError, OSError, KeyError, TypeError):
        return IMPLEMENTER_RUNS
    return max(IMPLEMENTER_RUNS, 1 + max(cap, used))  # a reserved repair wave is already authorized


def run_implementer(args: argparse.Namespace, repo: Path, core_root: Path, brief: str,
                    tasks_scripts: Path | None) -> int:
    peer, reason, code = implementer_peer(args, repo)
    if peer and args.phase is None:
        peer, reason, code = None, "--role implementer needs --phase N (the fix-loop cap counts per phase)", 2
    checkout, branch = None, ""
    if peer:
        checkout, branch, reason = implementer_checkout(Path(args.state), tasks_scripts)
        if not checkout:
            peer, code = None, 2
    if not peer:
        print(f"at peer run: {' '.join(reason.split())}", file=sys.stderr if code == 2 else sys.stdout)
        return code
    runs = Path(args.state).parent / f"phase-{args.phase}" / "implementer-runs"
    done = len(runs.read_text(encoding="utf-8").splitlines()) if runs.is_file() else 0
    if done >= implementer_cap(Path(args.state), args.phase):
        print(f"at peer run: phase {args.phase} already had {done} implementer runs; fix-loop cap reached: rule on "
              "the open findings (`Ruling:` lines), do not re-dispatch")
        return CAPPED
    brief = f"Code checkout: {checkout}, branch {branch}. Work only there.\n\n{brief}"
    repo = checkout  # the harness runs and HEAD is checked in the code checkout; model defaults came from the caller
    cli = peer[0]
    model, effort, _ = _defaults(repo, IMPLEMENTER, cli, args.model or peer[1], args.effort or peer[2])
    env = {DEPTH_ENV: "1"}
    before, failure = head_sha(repo), ""
    with tempfile.TemporaryDirectory() as tmp:
        harness = task_run.Harness(cli, repo, core_root, model, None, None, Path(tmp) / "peer.log",
                                   args.timeout or IMPLEMENTER_TIMEOUT, None, effort=effort)
        try:
            message, session = harness.run(IMPLEMENTER, IMPLEMENTER_FENCE + brief, writable=True, env=env)
            # Only a resumable session gets the reminder: a fresh writable run would redo the work.
            if session and message.strip() and task_run.parse_status(message) == "MISSING":
                again, _ = harness.run(IMPLEMENTER, task_run.STATUS_REMINDER, writable=True,
                                       session=session, env=env)
                if task_run.parse_status(again) != "MISSING":
                    message = again
        except task_run.RunError as exc:
            message, failure = "", " ".join(str(exc).split())
    if not message.strip():  # a writable run that failed may still have edited or committed: count it, check HEAD
        failure = failure or f"{cli} returned an empty reply"
        print(f"peer: unavailable ({failure})")
        _count_run(runs, "FAILED")
        return MOVED_HEAD if _moved(repo, before) else UNAVAILABLE
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"Peer: {cli} ({describe(*_defaults(repo, IMPLEMENTER, cli, model, effort))}), role {IMPLEMENTER}, "
                   f"{task_run.now_iso()}\n\n{message.rstrip()}\n", encoding="utf-8")
    status = task_run.parse_status(message)
    print(f"peer {cli} ({IMPLEMENTER}): {status} -> {out}")
    if status not in UNCOUNTED:
        _count_run(runs, status)
    return MOVED_HEAD if _moved(repo, before) else 0


def _count_run(runs: Path, status: str) -> None:
    runs.parent.mkdir(parents=True, exist_ok=True)
    with runs.open("a", encoding="utf-8") as fh:
        fh.write(f"{task_run.now_iso()} {status}\n")


def _moved(repo: Path, before: str | None) -> bool:
    after = head_sha(repo)
    if after != before:
        print(f"peer: the implementer moved HEAD from {before} to {after}; inspect `git log {before}..{after}` "
              "before any review, and undo it only on the owner's word")
    return after != before


RUN_FOLDERS = ("docs/tasks_manager/_runs", "docs/_plans/_runs")


BRIEF_MARK = "Peer brief (generated by `at peer brief`; do not edit)"


def out_refusal(value: str, repo: Path, *near: str | None, own: str = "Peer: ") -> str:
    """Why `--out` may not write `value`, or "". Symlinks resolve first. Allowed: a run folder or `.local/` of this
    checkout (`.local` is joined to the resolved root, so a `.local` link out of the checkout is refused), or a run
    folder of the hub when the `--brief` or `--state` file itself sits in that hub's run folder (a code-checkout run
    keeps its briefs there). Never the run-guard directory or anything under `.git`, so the option cannot remove the fence or
    plant a hook; and an existing file is replaced only when it is a peer reply (first line `Peer: `), so a state,
    verdict or pack in the run folder survives."""
    target = Path(value).resolve()
    guard = Path(os.environ.get("AGENTS_RUN_GUARD_DIR") or os.path.join(
        os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state"),
        "agents-template", "run-guard")).resolve()
    here = Path(_git_out(repo, "rev-parse", "--show-toplevel") or repo).resolve()
    roots = {here}
    for path in near:
        if path and (top := _git_out(Path(path).resolve().parent, "rev-parse", "--show-toplevel")):
            top = Path(top).resolve()
            if any(Path(path).resolve().is_relative_to(top / folder) for folder in RUN_FOLDERS):
                roots.add(top)
    inside = (not target.is_relative_to(guard) and ".git" not in target.parts
              and (target.is_relative_to(here / ".local")
                   or any(target.is_relative_to(root / folder) for root in roots for folder in RUN_FOLDERS)))
    if not inside:
        return f"--out must name a file under a run folder (docs/tasks_manager/_runs/, docs/_plans/_runs/) or .local/ of this checkout, or a run folder of the run's hub (got {value})"
    if target.is_file() and target.stat().st_size:
        with target.open(encoding="utf-8", errors="replace") as old:
            if not old.readline().startswith(own):
                what = "a peer reply (first line `Peer: `)" if own == "Peer: " else "a generated peer brief"
                return f"--out {value} exists and is not {what}; name a new file"
    return ""


def cmd_run(args: argparse.Namespace, repo: Path, core_root: Path, tasks_scripts: Path | None = None) -> int:
    args.tasks_scripts = tasks_scripts  # for the run-state lock of the cap note
    if why := out_refusal(args.out, repo, args.brief, args.state):
        print(f"at peer run: {why}", file=sys.stderr)
        return 2
    if not caller(args.from_cli) and not os.environ.get(DEPTH_ENV):
        print("at peer run: cannot tell which CLI is calling; pass --from claude|codex", file=sys.stderr)
        return 2
    if args.role == IMPLEMENTER:
        if args.advisory:
            print("at peer run: --advisory is for read-only roles", file=sys.stderr)
            return 2
        try:
            brief = Path(args.brief).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"at peer run: cannot read --brief: {exc}", file=sys.stderr)
            return 2
        return run_implementer(args, repo, core_root, brief, tasks_scripts)
    try:
        brief = SCOPE_FENCE + Path(args.brief).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"at peer run: cannot read --brief: {exc}", file=sys.stderr)
        return 2
    import push_policy
    push_review = args.role == "reviewer" and args.gate in ("push", "final") and not args.advisory
    try:
        target = args.target or _git_out(repo, "symbolic-ref", "--short", "-q", "HEAD")
        gate = push_policy.resolve(repo, "HEAD", target or "", args.remote, caller(args.from_cli)) if push_review else None
        if gate:
            if not target:
                raise GateError("detached HEAD: supply --target <destination-branch>")
            if gate["blockers"]:
                print("BLOCKED: " + "; ".join(gate["blockers"]))
                return UNAVAILABLE
            brief += (f"\nProject push gate. Review the committed range {gate['base']}..{gate['sha']} for "
                      f"{gate['remote']}/{target}. Required perspectives: {', '.join(gate['perspectives']) or 'peer review'}. "
                      "Inspect that entire range and return a single PASS or FAIL verdict.")
        if args.role == "reviewer":
            brief += ("\nMark [C] only with a reachable production input. A failure that needs an injected test hook "
                      "or getter, or sub-millisecond timer jitter, is [I].")
        peer, reason = pick(repo, args.from_cli, allow_self=not args.advisory, advisory=args.advisory)
        if not peer:
            return _unavailable(reason, repo, _no_gate(args), core_root)
        cli, model, effort = peer[0], args.model or peer[1], args.effort or peer[2]
        if cli in GATE_CLIS:  # the model policy fills what the call and the peer setting leave unset
            model, effort, _ = _defaults(repo, args.role, cli, model, effort)
        guarded = push_review and (bool(gate) or required(repo))
        with push_reservation(repo, args, gate["fix_cap"] if gate else GATE_RERUNS) if guarded else contextlib.nullcontext() as saved:
            return run_review(args, repo, core_root, brief, cli, model, effort, gate, saved)
    except push_policy.policy.PolicyError as exc:
        print(f"BLOCKED: project push policy: {exc}")
        return UNAVAILABLE
    except GateError as exc:
        print(f"at peer run: {exc}")
        return CAPPED


def run_review(args, repo, core_root, brief, cli, model, effort, gate, saved=None):
    env = {DEPTH_ENV: "1"}
    spent = bool(saved and saved.single)

    def no_review(why: str, cause: str | None = None) -> int:
        return _unavailable(why, repo, _no_gate(args), core_root, cause, spent)

    if saved and saved.carried:
        brief += ("\nStill open from the previous push gate (check each against this range):\n"
                  + "\n".join(f"- {line}" for line in saved.carried))
    reviewed = head_sha(repo)  # the commit under review; HEAD may move while the peer runs
    with contextlib.ExitStack() as stack:
        tmp = stack.enter_context(tempfile.TemporaryDirectory())
        if gate:
            common = repo / _git_out(repo, "rev-parse", "--git-common-dir")
            package = stack.enter_context(tempfile.NamedTemporaryFile(dir=common, suffix=".patch"))
            package.write(gate["patch"])
            package.flush()
            brief += f"\nCommitted diff for that exact range (read this file): {package.name}"
        timeout = args.timeout or 900
        if args.task_budget_usd is not None and args.timeout is not None:
            timeout = args.timeout  # The task driver also honors an explicit zero-second limit.
        harness = task_run.Harness(cli, repo, core_root, model, None, None, Path(tmp) / "peer.log",
                                   timeout, args.task_budget_usd, effort=effort)
        failed_output, dispatch = [""], harness._sh

        def keep_failure(*a, **kw):
            proc = dispatch(*a, **kw)
            if proc.returncode:
                failed_output[0] = _last_output(proc)
            return proc

        harness._sh = keep_failure  # the harness reduces stderr to a fixed phrase; the class needs the CLI's words
        try:
            started = task_run.evidence.stamp()
            message, session = harness.run(args.role, brief, writable=False, env=env)
            finished = task_run.evidence.stamp()
            if (message.strip() and task_run.parse_status(message) == "MISSING"
                    and not (saved and saved.single)):  # an auto gate is one dispatch, no format retry
                again, _ = harness.run(args.role, task_run.STATUS_REMINDER + brief, writable=False,
                                       session=session, env=env)
                if task_run.parse_status(again) != "MISSING":
                    message = again
            elif args.usage_fd is not None and cli == "claude" and message.strip():
                # One receipt cannot account for both sides of a format retry.
                observed = harness.dispatch_metadata()
                if session and observed.get("claude_session_id") == session:
                    observed.update(requested_model=harness.model, requested_effort=harness.effort)
                    metadata = task_run.evidence.peer_usage(observed, repo, started, finished)
                    data = json.dumps(metadata).encode()
                    if len(data) <= 8192:
                        with contextlib.suppress(OSError):
                            os.write(args.usage_fd, data)
        except task_run.RunError as exc:
            return no_review(str(exc), classify(str(exc), failed_output[0]))
    if not message.strip():
        return no_review(f"{cli} returned an empty reply")
    verdicts = ANY_VERDICT_RE.findall(message)
    # A CLI may report a failure as its reply: short, no status, no verdict, no findings. A real review that mentions
    # billing is not one.
    if (not verdicts and task_run.parse_status(message) == "MISSING" and len(message) < 600
            and not task_run.findings(message) and (cause := classify("", message))):
        if saved and not spent:
            saved(reviewed, verdict=False)
        return no_review(f"{cli} returned no verdict", cause)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    advisory = ", advisory" if args.advisory else ""
    shown = _defaults(repo, args.role, cli, model, effort) if cli in GATE_CLIS else (model, effort, None)
    out.write_text(f"Peer: {cli} ({describe(*shown)}), role {args.role}{advisory}, "
                   f"{task_run.now_iso()}\n\n"
                   f"{message.rstrip()}\n", encoding="utf-8")
    # a reply with a verdict is on disk: only that counts toward the push gate
    still_open = [] if verdicts[-1:] == ["PASS"] else [f"[{sev}] {text}" for sev, text in
                                                      dict.fromkeys(task_run.findings(message))]
    left = saved(reviewed, still_open, bool(verdicts)) if saved and (verdicts or not spent) else None
    if saved and not verdicts:
        print("peer: no verdict; the auto gate's one dispatch is used: file the open findings, then `at peer cap`" if spent
              else "peer: no verdict, so this run is not counted in the push gate" if left is None
              else f"peer: no verdict, but the gate forgives only {VERDICTLESS_FREE}: this run is counted")
    if not _no_gate(args) and (parked := _park_file(repo)):
        parked.unlink(missing_ok=True)  # the peer answered: the park, if any, is over
    found = list(dict.fromkeys(task_run.findings(message)))  # a reply may list a finding twice
    critical = sum(1 for severity, _ in found if severity == "C")
    count, mismatch = len(found), ""
    header = task_run.findings_header(message)
    if header and header[0] != count:  # trust the reviewer's own count over a parse that missed lines
        count, mismatch = header[0], ", count mismatch"
        critical = header[1].get("C", critical)
    status = "" if task_run.parse_status(message) != "MISSING" else ", no status line"
    print(f"peer {cli} ({args.role}): {verdicts[-1] if verdicts else 'no verdict'}, {count} finding(s), "
          f"{critical} critical{mismatch}{status} -> {out}")
    if args.advisory or cli not in GATE_CLIS:
        print("peer: advisory reply, no review stamp")
    elif args.role == "reviewer":
        if mismatch:
            print("peer: findings count mismatch, no review stamp; read the saved reply and rerun if needed")
            return MISMATCH
        if status or not verdicts:
            print("peer: reply has no status line or no verdict, no review stamp")
        elif head_sha(repo) != reviewed:
            print("peer: HEAD changed during the review, no review stamp; review the new HEAD")
        elif args.gate in ("push", "final"):
            import push_policy
            if push_policy.policy.passed_text(message):
                stamp_reviewed(repo, reviewed)
                if gate and gate["sha"] == reviewed:
                    push_policy.save(repo, gate, cli, out)
            elif left == 0:
                print("peer: not a clean PASS and this push gate's runs are spent, no review stamp. File each open "
                      f"finding as a follow-up task, then: at peer cap --report {out} --followup <ID>...")
            else:
                runs = f" ({left} run(s) left in this push gate)" if left else ""
                print(f"peer: not a clean PASS, no review stamp; fix what stands and re-run with --rerun{runs}")
    return 0


def cmd_brief(args: argparse.Namespace, repo: Path) -> int:
    """Write the brief of the final peer review, so no caller words it by hand: the range from the merge-base with
    the protected branch to HEAD, the goal, and the fixed relevance, reproduction and consequence lines."""
    if why := out_refusal(args.out, repo, own=BRIEF_MARK):
        print(f"at peer brief: {why}", file=sys.stderr)
        return 2
    goal = " ".join(args.goal.split()).rstrip(".")
    head, base = head_sha(repo), args.base and _git_out(repo, "rev-parse", "--verify", "-q", f"{args.base}^{{commit}}")
    if not args.base:
        names = (_git_config(repo, "--get", "agents.protectedBranches").stdout.strip() or "main master develop").split()
        base = next((b for name in names for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}")
                     if (b := _git_out(repo, "merge-base", ref, "HEAD"))), None)
    if not goal or not head or not base or base == head:
        print("at peer brief: " + ("--goal is empty" if not goal else "no commits to review: name the start of the "
              "range with --base <rev> (no protected branch has a merge-base before HEAD)"), file=sys.stderr)
        return 2
    criteria = f"Acceptance criteria: {args.criteria}\n" if args.criteria else ""
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"{BRIEF_MARK}\nStage: both\nTask description: {goal}. Review the whole change once; find what breaks.\n"
                   f"Diff: git diff {base}..{head}\n{criteria}{task_run.RELEVANCE}{task_run.REPRODUCE}{task_run.CONSEQUENCES}"
                   "Scope fence: read-only; do not edit files.\n"
                   "Reply: the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.\n",
                   encoding="utf-8")
    print(f"peer brief: {base[:9]}..{head[:9]} -> {out}")
    return 0


FOLLOWUP_RE = re.compile(r"[#\w][\w.#/:-]*")


def cmd_cap(args: argparse.Namespace, repo: Path) -> int:
    """FAIL-AT-CAP: the one way to a stamp without a PASS. The gate's runs are spent and the caller names the
    follow-up tasks that hold every open finding; the stamp and the receipt carry those ids."""
    import push_policy
    report = Path(args.report)
    try:
        text = report.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"at peer cap: cannot read --report: {exc}", file=sys.stderr)
        return 2
    first = re.match(r"Peer: (\S+) \(.*\), role reviewer, ", text)
    bad = [name for name in args.followup if not FOLLOWUP_RE.fullmatch(name)]
    if not first or first.group(1) not in GATE_CLIS or bad:
        print("at peer cap: --report must be a saved reviewer reply of `at peer run`" if not bad else
              f"at peer cap: not a task or issue id: {', '.join(bad)}", file=sys.stderr)
        return 2
    try:
        base, remote, target, _ = _gate_store(repo, args)
        gate = push_policy.resolve(repo, "HEAD", target, remote, caller(args.from_cli))
        cap = (gate["fix_cap"] if gate else GATE_RERUNS) + 1
        history = _history(base, target)
    except push_policy.policy.PolicyError as exc:
        print(f"BLOCKED: project push policy: {exc}")
        return UNAVAILABLE
    except (GateError, ValueError) as exc:
        print(f"at peer cap: {exc}")
        return CAPPED
    row = history[-1] if history else {}
    merged = _delivered(repo, remote, row.get("head"))  # merged work: a new gate, no runs yet
    runs = 0 if merged else row.get("runs", 0)
    open_before = []
    if row.get("single") and not merged:  # an auto gate is spent by its dispatch, whatever that brought back
        cap, runs, open_before = 1, 1, row.get("open", []) if not row.get("runs") else []
    early = args.early and " ".join(args.early.split())
    if early and not (re.match(r"Ruling: \S", early) or early == "no new reproduced [C]"):
        print('at peer cap: --early takes a quoted owner "Ruling: ..." or exactly "no new reproduced [C]"', file=sys.stderr)
        return 2
    if runs < cap and not (early and runs >= 1):
        print(f"at peer cap: this push gate had {runs} of {cap} peer runs; a stamp at the cap needs them spent "
              "(--early \"<reason>\" after one saved reply: an owner `Ruling:` or `no new reproduced [C]`). "
              "Fix what stands and re-run the review with --rerun")
        return CAPPED
    shown = f"early after {runs} runs ({early})" if early and runs < cap else f"after {runs} runs"
    sha = head_sha(repo)
    ids = ", ".join(dict.fromkeys(args.followup))
    stamp_reviewed(repo, sha, f"FAIL-AT-CAP follow-ups: {ids}")
    if gate and gate["sha"] == sha:
        push_policy.save(repo, gate, first.group(1), report, followups=list(dict.fromkeys(args.followup)))
    print(f"peer: FAIL-AT-CAP stamp on {(sha or '')[:9]}; follow-ups: {ids}")
    print("Put these lines in the PR description, criticals first:")
    print(f"peer review: FAIL-AT-CAP {shown}; open findings parked in {ids}")
    criticals = [f"[C] {finding}" for severity, finding in task_run.findings(text) if severity == "C"]
    for line in dict.fromkeys(criticals + [x for x in open_before if x.startswith("[C] ")]):
        print(f"- {line}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="at peer", description="read-only second opinion from the other agent CLI, "
                                                        "or its implementer when the owner asked for one")
    sub = p.add_subparsers(dest="action", required=True)
    enable = sub.add_parser("enable", help="allow these CLIs as peers in this checkout")
    enable.add_argument("cli", nargs="+", metavar="<cli>[:<model>[:<effort>]]")
    enable.add_argument("--required", action="store_true",
                        help="gates need the peer: exit 3 prints BLOCKED (stores agents.peerRequired=true)")
    sub.add_parser("disable", help="turn peer checks off in this checkout (also clears --required)")
    for name, text in (("status", "say which peer a call would use"), ("run", "run one peer check"),
                       ("cap", "after the push gate's runs are spent: stamp HEAD with the follow-up tasks that hold "
                               "every open finding (FAIL-AT-CAP)")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--from", dest="from_cli", choices=CLIS,
                         help="the CLI this session runs in (detected for Claude Code)")
    brief = sub.add_parser("brief", help="write the brief of the final peer review: range, goal and the fixed lines")
    brief.add_argument("--goal", required=True, help="one sentence: the goal of the whole task")
    brief.add_argument("--out", required=True, help="the brief file, inside a run folder or .local/")
    brief.add_argument("--criteria", help="file that holds the acceptance criteria (the task or plan file)")
    brief.add_argument("--base", help="start of the reviewed range (default: merge-base with the protected branch)")
    cap = sub.choices["cap"]
    cap.add_argument("--report", required=True, help="the last saved reviewer reply of this push gate")
    cap.add_argument("--followup", required=True, nargs="+", metavar="ID",
                     help="the follow-up task or issue ids that hold every open finding")
    cap.add_argument("--early", metavar="REASON", help="stamp before the runs are spent, after one saved reply: a quoted "
                     'owner "Ruling: ..." or exactly "no new reproduced [C]"')
    cap.add_argument("--remote", help="destination remote (default: branch remote or origin)")
    cap.add_argument("--target", help="intended destination branch; required on detached HEAD")
    run = sub.choices["run"]
    run.add_argument("--role", required=True, choices=ROLES)
    run.add_argument("--brief", required=True, help="file with the dispatch brief")
    run.add_argument("--out", required=True, help="file the peer's reply is saved to")
    run.add_argument("--task-budget-usd", type=float, help=argparse.SUPPRESS)
    run.add_argument("--usage-fd", type=int, help=argparse.SUPPRESS)
    run.add_argument("--state", help="--role implementer only: the run's state.md; its frontmatter must say "
                                     "`implementer: <cli>`, written only when the owner asked for that CLI")
    run.add_argument("--phase", type=int, help=f"--role implementer only: the phase; a fourth counted run of one "
                                                f"phase exits {CAPPED} (fix-loop cap) unless the phase allowance was extended")
    run.add_argument("--model", help="model for this call; default is the one in agents.peers, else the CLI's own")
    run.add_argument("--effort", help="reasoning effort for this call, as the peer CLI names it (e.g. low, medium, "
                                      "high); default is the one in agents.peers, else the CLI's own")
    run.add_argument("--timeout", type=int, help="seconds before the peer is killed "
                                                 f"(default 900; {IMPLEMENTER_TIMEOUT} for --role implementer)")
    run.add_argument("--advisory", action="store_true",
                     help="run the listed advisory peer (oc-glm) as an extra opinion: no gate, no stamp, never BLOCKED")
    run.add_argument("--gate", choices=("phase", "final", "push"), default="push",
                     help="only whole-range final/push reviews participate in the push gate")
    run.add_argument("--remote", help="destination remote for a push review (default: branch remote or origin)")
    run.add_argument("--target", help="intended destination branch; required on detached HEAD for a required peer")
    run.add_argument("--new-gate", metavar="OWNER_REASON", help="start a new scope on a changed revision, recording the owner decision")
    run.add_argument("--rerun", action="store_true",
                     help="required checkout: a stamp re-run on a fix diff in the same push gate; a gate allows "
                          f"{GATE_RERUNS + 1} saved replies (the first review and {GATE_RERUNS} re-runs), and exit "
                          f"{CAPPED} refuses one more")
    return p


def main(argv: list[str], repo: Path, core_root: Path, tasks_scripts: Path | None = None) -> int:
    try:
        return _main(argv, repo, core_root, tasks_scripts)
    except model_policy.PolicyError as exc:  # an invalid .agents/model-policy.json: never guess a model
        print(f"at peer: {exc}", file=sys.stderr)
        return 2


def _main(argv: list[str], repo: Path, core_root: Path, tasks_scripts: Path | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "run":
        if args.usage_fd is not None:
            if args.usage_fd < 3 or args.role != "reviewer" or args.gate != "final":
                return 2
            try:
                file = os.fstat(args.usage_fd)
                if not stat.S_ISREG(file.st_mode) or file.st_nlink:
                    return 2
                os.set_inheritable(args.usage_fd, False)
            except OSError:
                return 2
        return cmd_run(args, repo, core_root, tasks_scripts)
    return {"enable": cmd_enable, "disable": cmd_disable, "status": cmd_status, "cap": cmd_cap,
            "brief": cmd_brief}[args.action](args, repo)
