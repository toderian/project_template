"""`at peer` — a read-only second opinion from the other agent CLI, or, by the owner's request, its implementer.

A session running in Claude Code can ask Codex to review, and the reverse, when this checkout has
opted in: `git config agents.peers "<cli>[:<model>[:<effort>]] ..."` (local git config, so per repo and never
committed — the peer's provider receives the brief and every file the peer reads). The peer never
edits: Codex runs with `--yolo` (no sandbox) and is told not to edit, Claude runs without the edit
tools and with read-only git commands only. The dispatch itself is `task_run.Harness`, the same code `at task run` uses;
Codex runs on gpt-6-sol unless a model is set, under the Daybreak Blue cyber access program.

Exit codes of `at peer run` / `at peer status`: 0 a reply was saved (whatever its verdict) or a peer
is available; 3 no peer available, with one reason line; 2 usage error. A caller treats 3 as "go on
without the peer", never as a failed review, unless this checkout set `agents.peerRequired`
(`at peer enable <cli> --required`): then 3 is also followed by a `BLOCKED` line and a gate must stop.
4 a reply was saved but its findings count disagrees with its lines (no stamp). In a required checkout a
reviewer run counts toward its push gate (<git-common-dir>/agents/peer-gates/<branch>): a run without
`--rerun` is the gate's first review and starts the count; after two `--rerun` runs a third exits 5 without
starting the peer, until a push or a first review starts a new count.

`--role implementer` is the one writable role. It ignores `agents.peers`: it runs only when the run
state named by `--state` carries `implementer: <cli>`, a line the orchestrator writes when the owner
asked for that CLI to implement this run, never on its own judgement. The peer edits the working tree
and must not commit; the caller reviews and commits. Exit 6: the implementer moved HEAD.

Python 3 stdlib only. Imported by lib/at.py; do not run directly.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import task_run  # lib/task_run.py, next to this file

CLIS = ("claude", "codex")
IMPLEMENTER = "implementer"  # the writable role; gated by the run state, not by agents.peers
ROLES = ("reviewer", "plan-critic", "security-auditor", IMPLEMENTER)
CONFIG_KEY = "agents.peers"
REQUIRED_KEY = "agents.peerRequired"  # "true": a gate needs the peer; unavailable means BLOCKED
DEPTH_ENV = "AT_PEER_DEPTH"  # set on the peer process; a peer never starts a peer of its own
UNAVAILABLE = 3
MISMATCH = 4  # reply saved, but its findings header and the parsed lines disagree: no stamp
CAPPED = 5  # required checkout: a --rerun after the gate's first review and GATE_RERUNS re-runs
MOVED_HEAD = 6  # the implementer committed or moved HEAD; its reply is saved, the caller inspects
GATE_RERUNS = 2  # peer-check.md "Push stamp in a required checkout": at most two runs after the first
# The only shell commands a Claude peer may run; Codex runs with --yolo and only its brief keeps it read-only.
READ_ONLY_GIT = ["git show:*", "git diff:*", "git log:*", "git status:*"]
SCOPE_FENCE = "Scope fence: read-only; do not edit files, commit, or start agents.\n\n"
IMPLEMENTER_FENCE = ("Scope fence: edit only the files the brief allows; do not commit, push, reset, stash, "
                     "or start agents. The caller reviews and commits your work.\n\n")
IMPLEMENTER_TIMEOUT = 3600
IMPLEMENTER_RUNS = 4  # first run + three fix rounds per phase; a fifth counted dispatch exits CAPPED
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
    proc = _git_config(repo, "--get", CONFIG_KEY)
    return parse_entries(proc.stdout)[0] if proc.returncode == 0 else []


def required(repo: Path) -> bool:
    proc = _git_config(repo, "--type=bool", "--get", REQUIRED_KEY)
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def _git_out(repo: Path, *a: str) -> str | None:
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=False)
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else None


def head_sha(repo: Path) -> str | None:
    return _git_out(repo, "rev-parse", "HEAD")


def patch_id(repo: Path) -> str | None:
    """Id of the branch diff against the protected branch; block-dangerous-git.sh computes the same one."""
    names = (_git_config(repo, "--get", "agents.protectedBranches").stdout.strip() or "main master develop").split()
    for name in names:
        for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"):  # local only, no network
            base = _git_out(repo, "merge-base", ref, "HEAD")
            if base:
                return _diff_patch_id(repo, base, "HEAD")
    return None


def _diff_patch_id(repo: Path, base: str, tip: str) -> str | None:
    diff = subprocess.run(["git", "-C", str(repo), "diff", base, tip, "--", ":/",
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


def stamp_reviewed(repo: Path, sha: str | None) -> str | None:
    """Record the reviewed commit, and its diff's patch id, under <git-common-dir>/agents/peer-reviewed/; the push hook reads them."""
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    if not sha or not common:
        return None
    pid = patch_id(repo)
    for name in (sha, f"patch-{pid}" if pid else None):
        if name:
            stamp = (repo / common) / "agents" / "peer-reviewed" / name  # an absolute `common` wins over `repo`
            stamp.parent.mkdir(parents=True, exist_ok=True)
            stamp.write_text(f"{task_run.now_iso()}\n", encoding="utf-8")
    return sha


def _gate_file(repo: Path) -> tuple[Path, str] | None:
    """The run count of this branch's push gate, and the remote sha that names the gate.

    A gate runs from the first peer review of unpushed commits until a push: the push moves
    refs/remotes/<remote>/<branch>, so a new remote sha starts a new gate. Only the branch's own
    remote ref names it: an upstream on another branch moves with other people's pushes. A
    detached HEAD has no gate, so it is not capped."""
    common = _git_out(repo, "rev-parse", "--git-common-dir")
    branch = _git_out(repo, "symbolic-ref", "--short", "-q", "HEAD")
    if not common or not branch:
        return None
    name = _git_config(repo, "--get", f"branch.{branch}.remote").stdout.strip() or "origin"
    remote = _git_out(repo, "rev-parse", "--verify", "-q", f"refs/remotes/{name}/{branch}") or "-"
    return (repo / common) / "agents" / "peer-gates" / branch.replace("/", "%2F"), remote


def gate_runs(repo: Path, rerun: bool) -> tuple[Path, str, int] | None:
    """Peer runs so far in this push gate; a run without --rerun is a first review and starts at 0.
    None when the branch cannot be named."""
    found = _gate_file(repo)
    if not found:
        return None
    path, remote = found
    try:
        saved_remote, runs = path.read_text(encoding="utf-8").split()
        count = int(runs) if saved_remote == remote and rerun else 0
    except (OSError, ValueError):
        count = 0
    return path, remote, count


def caller(from_arg: str | None) -> str | None:
    """Which CLI is asking: the flag, else Claude Code's own marker in the environment."""
    return from_arg or ("claude" if os.environ.get("CLAUDECODE") else None)


def pick(repo: Path, from_arg: str | None) -> tuple[tuple[str, str | None, str | None] | None, str]:
    """((cli, model, effort), "") for the peer to use, or (None, reason)."""
    if os.environ.get(DEPTH_ENV):
        return None, "this session is itself a peer check"
    entries = configured(repo)
    if not entries:
        return None, f"not enabled for this checkout; run: at peer enable <{'|'.join(CLIS)}>"
    who = caller(from_arg)
    others = [e for e in entries if e[0] != who]
    if not others:
        return None, f"{CONFIG_KEY} lists only {who}, the calling CLI"
    if not shutil.which(others[0][0]):
        return None, f"{others[0][0]} is not on PATH"
    return others[0], ""


def describe(model: str | None, effort: str | None, cyber: str | None = None) -> str:
    return f"model {model or 'default'}, effort {effort or 'default'}" + (f", cyber {cyber}" if cyber else "")


def _codex_defaults(cli: str, model: str | None, effort: str | None) -> tuple[str | None, str | None, str | None]:
    """(model, effort, cyber program) as the dispatch will run them: Codex fills in its model and program."""
    if cli == "codex":
        return model or task_run.CODEX_MODEL, effort, task_run.CODEX_CYBER
    return model, effort, None


def doctor_findings(repo: Path) -> list[tuple[str, str]]:
    """One line per CLI this checkout lists as a peer; nothing when the feature is off."""
    return [("OK", f"peer check: {cli} is on PATH") if shutil.which(cli) else
            ("WARN", f"peer check: {CONFIG_KEY} lists {cli}, which is not on PATH; "
                     f"install it or run `at peer disable`")
            for cli, _, _ in configured(repo)]


def _unavailable(reason: str, repo: Path) -> int:
    print(f"peer: unavailable ({' '.join(reason.split())})")
    if required(repo):
        print(f"BLOCKED: peer review is required in this checkout ({REQUIRED_KEY}); fix the peer setup, "
              "or turn it off on purpose with `at peer disable`. Do not skip the gate.")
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
    peer, reason = pick(repo, args.from_cli)
    if not peer:
        return _unavailable(reason, repo)
    print(f"peer: {peer[0]} ({describe(*_codex_defaults(*peer))})" + (", required" if required(repo) else ""))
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
    if done >= IMPLEMENTER_RUNS:
        print(f"at peer run: phase {args.phase} already had {done} implementer runs; fix-loop cap reached: rule on "
              "the open findings (`Ruling:` lines), do not re-dispatch")
        return CAPPED
    brief = f"Code checkout: {checkout}, branch {branch}. Work only there.\n\n{brief}"
    repo = checkout  # the harness runs and HEAD is checked in the code checkout; model defaults came from the caller
    cli, model, effort = peer[0], args.model or peer[1], args.effort or peer[2]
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
    out.write_text(f"Peer: {cli} ({describe(*_codex_defaults(cli, model, effort))}), role {IMPLEMENTER}, "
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


def cmd_run(args: argparse.Namespace, repo: Path, core_root: Path, tasks_scripts: Path | None = None) -> int:
    if not caller(args.from_cli) and not os.environ.get(DEPTH_ENV):
        print("at peer run: cannot tell which CLI is calling; pass --from claude|codex", file=sys.stderr)
        return 2
    if args.role == IMPLEMENTER:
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
    peer, reason = pick(repo, args.from_cli)
    if not peer:
        return _unavailable(reason, repo)
    cli, model, effort = peer[0], args.model or peer[1], args.effort or peer[2]
    gate = gate_runs(repo, args.rerun) if args.role == "reviewer" and required(repo) else None
    if gate and gate[2] > GATE_RERUNS:
        print(f"at peer run: this push gate already had {gate[2]} peer runs (the first review and {GATE_RERUNS} "
              "re-runs). Stop and report to the owner (peer-check.md, Push stamp in a required checkout). "
              "A full-range review of new work is a first review: run it without --rerun.")
        return CAPPED
    env = {DEPTH_ENV: "1"}
    reviewed = head_sha(repo)  # the commit under review; HEAD may move while the peer runs
    with tempfile.TemporaryDirectory() as tmp:
        harness = task_run.Harness(cli, repo, core_root, model, None, None, Path(tmp) / "peer.log",
                                   args.timeout or 900, None, checks=READ_ONLY_GIT, effort=effort)
        try:
            message, session = harness.run(args.role, brief, writable=False, env=env)
            if message.strip() and task_run.parse_status(message) == "MISSING":
                again, _ = harness.run(args.role, task_run.STATUS_REMINDER + brief, writable=False,
                                       session=session, env=env)
                if task_run.parse_status(again) != "MISSING":
                    message = again
        except task_run.RunError as exc:
            return _unavailable(str(exc), repo)
    if not message.strip():
        return _unavailable(f"{cli} returned an empty reply", repo)
    if gate:  # every reply counts, whatever its verdict (peer-check.md)
        gate[0].parent.mkdir(parents=True, exist_ok=True)
        gate[0].write_text(f"{gate[1]} {gate[2] + 1}\n", encoding="utf-8")
        print(f"peer: run {gate[2] + 1} of {GATE_RERUNS + 1} in this push gate")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"Peer: {cli} ({describe(*_codex_defaults(cli, model, effort))}), role {args.role}, {task_run.now_iso()}\n\n"
                   f"{message.rstrip()}\n", encoding="utf-8")
    verdicts = ANY_VERDICT_RE.findall(message)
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
    if args.role == "reviewer":
        if mismatch:
            print("peer: findings count mismatch, no review stamp; read the saved reply and rerun if needed")
            return MISMATCH
        if status or not verdicts:
            print("peer: reply has no status line or no verdict, no review stamp")
        elif head_sha(repo) != reviewed:
            print("peer: HEAD changed during the review, no review stamp; review the new HEAD")
        else:
            stamp_reviewed(repo, reviewed)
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
    for name, text in (("status", "say which peer a call would use"), ("run", "run one peer check")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--from", dest="from_cli", choices=CLIS,
                         help="the CLI this session runs in (detected for Claude Code)")
    run = sub.choices["run"]
    run.add_argument("--role", required=True, choices=ROLES)
    run.add_argument("--brief", required=True, help="file with the dispatch brief")
    run.add_argument("--out", required=True, help="file the peer's reply is saved to")
    run.add_argument("--state", help="--role implementer only: the run's state.md; its frontmatter must say "
                                     "`implementer: <cli>`, written only when the owner asked for that CLI")
    run.add_argument("--phase", type=int, help=f"--role implementer only: the phase; a fifth counted run of one "
                                                f"phase exits {CAPPED} (fix-loop cap)")
    run.add_argument("--model", help="model for this call; default is the one in agents.peers, else the CLI's own")
    run.add_argument("--effort", help="reasoning effort for this call, as the peer CLI names it (e.g. low, medium, "
                                      "high); default is the one in agents.peers, else the CLI's own")
    run.add_argument("--timeout", type=int, help="seconds before the peer is killed "
                                                 f"(default 900; {IMPLEMENTER_TIMEOUT} for --role implementer)")
    run.add_argument("--rerun", action="store_true",
                     help="required checkout: a stamp re-run on a fix diff in the same push gate; a gate allows its "
                          f"first review and {GATE_RERUNS} re-runs, and exit {CAPPED} refuses one more")
    return p


def main(argv: list[str], repo: Path, core_root: Path, tasks_scripts: Path | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "run":
        return cmd_run(args, repo, core_root, tasks_scripts)
    return {"enable": cmd_enable, "disable": cmd_disable, "status": cmd_status}[args.action](args, repo)
