"""`at peer` — a read-only second opinion from the other agent CLI.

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
ROLES = ("reviewer", "plan-critic", "security-auditor")
CONFIG_KEY = "agents.peers"
REQUIRED_KEY = "agents.peerRequired"  # "true": a gate needs the peer; unavailable means BLOCKED
DEPTH_ENV = "AT_PEER_DEPTH"  # set on the peer process; a peer never starts a peer of its own
UNAVAILABLE = 3
MISMATCH = 4  # reply saved, but its findings header and the parsed lines disagree: no stamp
CAPPED = 5  # required checkout: a --rerun after the gate's first review and GATE_RERUNS re-runs
GATE_RERUNS = 2  # peer-check.md "Push stamp in a required checkout": at most two runs after the first
# The only shell commands a Claude peer may run; Codex runs with --yolo and only its brief keeps it read-only.
READ_ONLY_GIT = ["git show:*", "git diff:*", "git log:*", "git status:*"]
SCOPE_FENCE = "Scope fence: read-only; do not edit files, commit, or start agents.\n\n"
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
                diff = subprocess.run(["git", "-C", str(repo), "diff", base, "HEAD", "--", ":/",
                                       ":(top,exclude)docs/tasks_manager/"], capture_output=True, check=False)
                pid = subprocess.run(["git", "-C", str(repo), "patch-id", "--verbatim"], input=diff.stdout,
                                     capture_output=True, check=False).stdout.decode().split()
                return pid[0] if diff.returncode == 0 and pid else None  # empty diff: no patch stamp
    return None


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


def cmd_run(args: argparse.Namespace, repo: Path, core_root: Path) -> int:
    if not caller(args.from_cli) and not os.environ.get(DEPTH_ENV):
        print("at peer run: cannot tell which CLI is calling; pass --from claude|codex", file=sys.stderr)
        return 2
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
                                   args.timeout, None, checks=READ_ONLY_GIT, effort=effort)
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
    p = argparse.ArgumentParser(prog="at peer", description="read-only second opinion from the other agent CLI")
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
    run.add_argument("--model", help="model for this call; default is the one in agents.peers, else the CLI's own")
    run.add_argument("--effort", help="reasoning effort for this call, as the peer CLI names it (e.g. low, medium, "
                                      "high); default is the one in agents.peers, else the CLI's own")
    run.add_argument("--timeout", type=int, default=900, help="seconds before the peer is killed (default 900)")
    run.add_argument("--rerun", action="store_true",
                     help="required checkout: a stamp re-run on a fix diff in the same push gate; a gate allows its "
                          f"first review and {GATE_RERUNS} re-runs, and exit {CAPPED} refuses one more")
    return p


def main(argv: list[str], repo: Path, core_root: Path) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "run":
        return cmd_run(args, repo, core_root)
    return {"enable": cmd_enable, "disable": cmd_disable, "status": cmd_status}[args.action](args, repo)
