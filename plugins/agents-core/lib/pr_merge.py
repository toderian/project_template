"""`at pr merge | stack | status`: the merge gate of a run (plan owner-grants-and-merge, Phase 2). A hub PR merges
with no grant; a code PR needs the owner's merge grant (looked up under the ledger repo) and every gate, else it waits
as `Merge pending:` (owner notified once) while work stacks on its branch. Fail closed: any gh or git doubt refuses.
Exit codes: 0 done, 1 error, 2 usage, 3 refused or pending. stdlib only.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

import git_rules  # lib/git_rules.py: check
import grants  # lib/grants.py, next to this file
import peer  # lib/peer.py: stamp_ok, required, _git_out (reads)

# owner and repo: GitHub's name characters, never `.` or `..` (sup_guard's `pr-url` class is a copy)
URL = re.compile(r"https://([A-Za-z0-9.-]+)/((?!\.\.?/)[A-Za-z0-9_.-]+/(?!\.\.?/pull/)[A-Za-z0-9_.-]+)/pull/([0-9]+)\Z")
WAIT_MAX = 3600  # the longest --wait-max, in seconds
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
PR_FIELDS = ("url,number,state,mergeable,isCrossRepository,headRefName,headRefOid,baseRefName,files,changedFiles,"
             "statusCheckRollup,commits,mergeCommit,mergedAt")
REPO_FIELDS = "viewerDefaultMergeMethod,mergeCommitAllowed,squashMergeAllowed,rebaseMergeAllowed,defaultBranchRef"
METHODS = (("MERGE", "--merge", "mergeCommitAllowed"), ("SQUASH", "--squash", "squashMergeAllowed"),
           ("REBASE", "--rebase", "rebaseMergeAllowed"))
USAGE = ("usage: at pr merge <PR-URL> --task <ID> [--wait-max S] [--no-ask] | stack <PR-URL> --branch NAME --task <ID> "
         "| stack --rebase|--push NAME --task <ID> | status --task <ID>  [--state FILE]")


class Fail(Exception):
    """A refusal or error with the reason the owner reads."""


def gh(args: list[str], url: str, cwd=None, want_json: bool = True):
    """gh for the PR at `url`, on its host (GH_HOST); a Fail when gh is missing, fails or returns no JSON object."""
    try:
        p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60, cwd=cwd,
                           env={**os.environ, "GH_HOST": URL.match(url).group(1)})
    except FileNotFoundError:
        raise Fail("gh is not on PATH")
    except (OSError, subprocess.SubprocessError) as e:
        raise Fail(f"gh did not run: {e}")
    if p.returncode != 0:
        raise Fail(f"gh {' '.join(args[:2])} failed: {(p.stderr.strip().splitlines() or ['no output'])[0][:200]}")
    if not want_json:
        return p.stdout
    try:
        out = json.loads(p.stdout)
    except ValueError:
        raise Fail(f"gh {' '.join(args[:2])} returned unparseable JSON")
    if not isinstance(out, dict):
        raise Fail(f"gh {' '.join(args[:2])} returned no JSON object")
    return out


def git_ok(cwd, *args) -> bool:
    """A git command run for its effect (peer._git_out reads; it cannot tell a silent success from a failure)."""
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, timeout=120).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def now() -> str:
    return dt.datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


class Run:
    """The run: state.md in the ledger checkout (`docs/tasks_manager/_runs/<ID>/` or `docs/_plans/_runs/<ID>/`)."""

    def __init__(self, task: str, state_arg: str | None):
        if not ID.match(task or ""):
            raise Fail(f"--task {task!r} is not a task id or plan name")
        if state_arg:
            self.state = Path(state_arg).resolve()
            top = peer._git_out(self.state.parent, "rev-parse", "--show-toplevel")
        else:
            top = peer._git_out(Path.cwd(), "rev-parse", "--show-toplevel")
            self.state = next((Path(top) / d / task / "state.md" for d in ("docs/tasks_manager/_runs", "docs/_plans/_runs")
                               if top and (Path(top) / d / task / "state.md").is_file()), Path("/nonexistent"))
        if self.state.parent.parent.name == "_runs" and self.state.parent.name != task:
            raise Fail(f"--state {self.state} is the run of {self.state.parent.name}, not of --task {task}")
        if not top or not self.state.is_file():
            raise Fail(f"no state.md for {task} (looked in docs/tasks_manager/_runs/ and docs/_plans/_runs/; or pass --state)")
        self.task, self.ledger = task, Path(top)
        self.task_file = next(iter(sorted((self.ledger / "docs/tasks_manager/_todos").glob(f"{task}-*.md"))), None)
        self.task_text = self.task_file.read_text(errors="replace") if self.task_file else ""
        self.text = self.state.read_text(errors="replace") + "\n" + self.task_text

    def lines(self, prefix: str) -> list[str]:
        return [x[len(prefix):].strip() for x in self.state.read_text(errors="replace").splitlines() if x.startswith(prefix)]

    def append(self, line: str) -> None:
        text = self.state.read_text(errors="replace")
        with self.state.open("a", encoding="utf-8") as fh:
            fh.write(("" if text.endswith("\n") or not text else "\n") + line + "\n")

    def merged(self, url: str) -> bool:
        return any(x.split()[:1] == [url] for x in self.lines("Merged:"))

    def pending(self) -> dict[str, str]:
        """url -> last pending line, for every `Merge pending:` PR parse_pending keeps, and every unmerged PR url whose
        branch is `-` (gh pr view failed before the branch was known; parse_pending leaves those out of stack hints)."""
        ok = parse_pending(self.state.read_text(errors="replace"))
        merged = {w[0] for x in self.lines("Merged:") if (w := x.split())}
        return {w[0]: x for x in self.lines("Merge pending:") if (w := x.split()) and (
            w[0] in ok or (len(w) >= 2 and w[1] == "-" and URL.match(w[0]) and w[0] not in merged))}

    def listed(self, url: str) -> bool:
        return url in [x.split()[0] for x in self.lines("PR:") if x.split()]

    def allowed(self) -> list[Path]:
        """The run's code checkouts: code_repo:, Repos slugs; with neither, the ledger checkout itself."""
        return [p.resolve() for p in grants.run_repos(self.ledger, self.text) or [self.ledger]]

    def notify(self, title: str, event: str, body: str) -> bool:
        """`at notify`, once per event key across this run's sessions (the session is the state file's hash). False only
        when a configured send failed: `at notify` exits 0 when it sent, sent earlier, or has no command to send with."""
        session = "pr-" + hashlib.sha1(str(self.state).encode()).hexdigest()[:12]
        at = Path(__file__).resolve().parents[1] / "bin" / "at"
        try:
            return subprocess.run([str(at), "notify", title[:200], "--event", event, "--session", session], input=body,
                                  text=True, cwd=self.ledger, timeout=20, capture_output=True).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


def parse_pending(text: str) -> dict[str, str]:
    """{url: branch} of the `Merge pending: <url> <branch> <gate>` lines of a state.md text whose url fullmatches URL,
    whose branch is a plain_branch and whose url has no `Merged: <url>` line; any other line is ignored. The one reader
    of these lines (Run.pending, sup_workers.pending_merges), so only validated tokens reach a prompt."""
    lines = text.splitlines()
    merged = {w[0] for x in lines if x.startswith("Merged:") and (w := x[len("Merged:"):].split())}
    out = {}
    for x in lines:
        w = x[len("Merge pending:"):].split() if x.startswith("Merge pending: ") else []
        if len(w) >= 2 and URL.match(w[0]) and w[0] not in merged and plain_branch(w[1]):
            out[w[0]] = w[1]
    return out


def view(url: str) -> dict:
    pr = gh(["pr", "view", url, "--json", PR_FIELDS], url)
    for field in ("state", "headRefName", "headRefOid", "baseRefName"):
        if not isinstance(pr.get(field), str):
            raise Fail(f"gh pr view returned no {field}")
    return pr


def checkout_for(run: Run, url: str) -> Path | None:
    """The local checkout of the PR's repo among the run's checkouts and the ledger, matched by `gh repo view` there.
    It locates a checkout only; it never decides hub (that is the owner's recorded identity)."""
    want = URL.match(url).group(2).lower()
    for c in dict.fromkeys(run.allowed() + [run.ledger.resolve()]):
        try:
            if c.is_dir() and str(gh(["repo", "view", "--json", "nameWithOwner"], url, cwd=c).get("nameWithOwner", "")).lower() == want:
                return c
        except Fail:
            continue
    return None


def check_gates(pr: dict, hub: bool) -> list[str]:
    """Failed or pending checks refuse; a code PR also needs at least one SUCCESS (skipped and neutral are ignored)."""
    rollup = pr.get("statusCheckRollup")
    if not isinstance(rollup, list):
        return ["gh pr view returned no statusCheckRollup"]
    ok, failed, pending = 0, [], []
    for c in rollup:
        c = c if isinstance(c, dict) else {}
        name = str(c.get("name") or c.get("context") or "?")[:60]
        verdict = c.get("state") if "state" in c and "conclusion" not in c else (
            c.get("conclusion") if c.get("status") == "COMPLETED" else "PENDING")
        if verdict == "SUCCESS":
            ok += 1
        elif verdict in ("PENDING", "EXPECTED"):
            pending.append(name)
        elif verdict not in ("NEUTRAL", "SKIPPED"):
            failed.append(name)
    return ([f"checks failed: {', '.join(failed)}"] if failed else []) + \
        ([f"checks pending: {', '.join(pending)}"] if pending else []) + \
        (["no successful CI check"] if not hub and not ok and not failed and not pending else [])


def verified(run: Run, pr: dict) -> str | None:
    """None when verify passed after the PR head commit, else the gate that failed."""
    try:
        head = dt.datetime.fromisoformat(str(pr["commits"][-1]["committedDate"]).replace("Z", "+00:00"))
        if head.tzinfo is None:
            raise ValueError
    except (IndexError, KeyError, TypeError, ValueError):
        head = None
    if run.task_file:
        log = re.split(r"(?m)^(?=###\s.*-\s*Verification\b)", run.task_text)
        if len(log) < 2:
            return "verify: no `### … - Verification` entry in the task's execution log"
        m = re.search(r"(?m)^\W*Verdict\W*:\W*([A-Z_]+)", re.split(r"(?m)^#{1,3}\s", log[-1][3:], maxsplit=1)[0])
        if not (m and m.group(1) == "PASS"):
            return f"verify: latest Verification verdict is {m.group(1) if m else 'missing'}"
        # `### <timestamp> - Verification` (task-ledger: 2026-04-15T14:30:00, local time when it has no offset); a date
        # alone is no time
        when = re.match(r"###\s+(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?)\s", log[-1])
        try:
            at = dt.datetime.fromisoformat(when.group(1).replace("Z", "+00:00"))
        except (AttributeError, ValueError):
            return "verify: the latest Verification entry has no `<date>T<time>` in its heading to compare with the PR head"
        at = at if at.tzinfo else at.astimezone()
        if head is None:
            return "verify: no head commit date to compare the Verification entry with"
        return None if at > head else "verify: the latest Verification PASS is older than the PR head commit"
    try:
        at = dt.datetime.fromisoformat(run.lines("Verified: PASS")[-1].split()[0].replace("Z", "+00:00"))
        if at.tzinfo is None or head is None:
            raise ValueError
    except (IndexError, KeyError, TypeError, ValueError):
        return "verify: no readable `Verified: PASS <ISO time>` line in state.md, or no head commit date"
    return None if at > head else "verify: the last `Verified: PASS` is older than the PR head commit"


def fetch(c: Path, pr: dict) -> bool:
    # PR branch names are the author's text and `check-ref-format` accepts `refs/heads/--upload-pack=x`: a name that
    # starts with `-` would reach `git fetch` as an option, so it is refused before any git call
    if any(str(pr.get(k) or "-").startswith("-") for k in ("headRefName", "baseRefName")):
        return False
    if not git_ok(c, "fetch", "-q", "origin", pr["headRefName"], pr["baseRefName"]):
        git_ok(c, "fetch", "-q", "origin", f"pull/{pr.get('number')}/head", pr["baseRefName"])
    return peer._git_out(c, "rev-parse", "-q", "--verify", f"{pr['headRefOid']}^{{commit}}") is not None


def plain_branch(b: str, c: Path | None = None) -> bool:
    """A short branch name git reads as refs/heads/<b> only (the push hook's plain_branch): never a ref path such as
    `refs/heads/main`, `heads/main`, `tags/v1` or `<remote>/x` (a remote of checkout `c`), nor `HEAD`/`@`, which would
    reach another ref than the name the checks compare. The lease push pins the destination to refs/heads/<b> too."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", b or "") or b in ("HEAD", "@") \
            or b.startswith(("refs/", "heads/", "tags/", "notes/", "remotes/", "origin/")):
        return False
    if c is not None and "/" in b and b.split("/")[0] in (peer._git_out(c, "remote") or "").split():
        return False
    p = subprocess.run(["git", "check-ref-format", "--branch", b], capture_output=True, text=True, check=False)
    return p.returncode == 0 and p.stdout.strip() == b


def reserved(run: Run, c: Path | None, branch: str, info: dict) -> bool:
    """`branch` is the default, an integration (.config/repos.project.md) or a protected branch; an unknown default or
    an unreadable registry counts as reserved (fail closed)."""
    import sup_workers  # lib/sup_workers.py: _repos, the one reader of the repo registry
    try:
        integration = {v[1] for v in sup_workers._repos(run.ledger)[0].values()}
    except Exception:
        return True
    protected = ((peer._git_out(c, "config", "--get", "agents.protectedBranches") if c else None) or "main master develop")
    default = (info.get("defaultBranchRef") or {}).get("name")
    return not default or branch in (default, *integration) or any(fnmatch.fnmatchcase(branch, p) for p in protected.split())


def worktree_of(c: Path, branch: str) -> str | None:
    for block in (peer._git_out(c, "worktree", "list", "--porcelain") or "").split("\n\n"):
        if f"branch refs/heads/{branch}" in block.splitlines():
            return block.splitlines()[0][len("worktree "):]
    return None


# ---- merge --------------------------------------------------------------------------------------

def cmd_merge(url: str, run: Run, wait_max: float, ask: bool = True) -> int:
    """Fail closed: a gh or git failure before the merge call is a refusal like a failed gate."""
    seen = {"hub": None, "branch": "-", "ask": ask}  # hub: None until the PR's kind is known
    try:
        return merge_gated(url, run, wait_max, seen)
    except Fail as e:
        if seen["hub"] is None:
            seen["hub"] = kind_before_view(run, url)
        return refuse(run, url, seen, [str(e)])


def kind_before_view(run: Run, url: str) -> bool | None:
    """The PR's kind when gh pr view gave no answer, from its url alone: a repo the owner marked is hub; the ledger
    checkout's own repo stays unknown (a docs-only PR there may be a hub PR); any other repo is a code PR."""
    ident = grants.repo_identity(url) or ""
    if grants.hub_marked(ident):
        return True
    ledger = grants.repo_identity(peer._git_out(run.ledger, "remote", "get-url", "origin") or "")
    return None if not ledger or ledger == ident else False


def session() -> str:
    """Codex's own session id first: a Codex run started from a Claude shell inherits the outer CLAUDE_CODE_SESSION_ID."""
    return os.environ.get("CODEX_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""


def merge_gated(url: str, run: Run, wait_max: float, seen: dict) -> int:
    pr = view(url)
    seen["branch"] = pr["headRefName"]
    if pr["state"] == "MERGED":
        return record_merged(run, url, pr)
    c = checkout_for(run, url)

    def kind(pr: dict) -> bool:
        """Hub or code, decided from this view of the PR (its files at its current head)."""
        files = [f.get("path", "") for f in pr.get("files") or [] if isinstance(f, dict)]
        complete = isinstance(pr.get("changedFiles"), int) and pr["changedFiles"] == len(files)  # gh lists 100 at most
        return grants.is_hub(c, files if complete else [], run.text, grants.repo_identity(url) or "")
    seen["hub"] = hub = kind(pr)
    poll, deadline = float(os.environ.get("AT_PR_POLL_SECONDS") or 20), time.monotonic() + wait_max
    while hub and (pr.get("mergeable") == "UNKNOWN" or any(g.startswith("checks pending") for g in check_gates(pr, hub))) \
            and time.monotonic() < deadline:  # a hub PR right after its push: wait for GitHub, then decide
        time.sleep(poll)
        pr = view(url)
        # decided again at the head that will merge (--match-head-commit): a push during the wait that leaves the hub
        # rules (a file outside docs/ or .config/) makes it a code PR, with every code gate
        seen["branch"], seen["hub"] = pr["headRefName"], kind(pr)
        hub = seen["hub"]
    gates = [] if pr["state"] == "OPEN" else [f"PR is {pr['state'].lower()}"]
    gates += ["fork PR (head in another repo)"] if pr.get("isCrossRepository") is not False else []
    if pr.get("mergeable") != "MERGEABLE":
        gates.append("conflicts" if pr.get("mergeable") == "CONFLICTING" else "mergeable state unknown")
    gates += [] if run.listed(url) else ["no `PR: <url>` line in state.md"]
    gates += check_gates(pr, hub)
    scope, use_yes = "-", False
    if not hub:
        eff = grants.effective(run.ledger, run.task)
        scope = ", ".join(x.split(": ", 1)[1] for x in eff["from"] if x.startswith("merge:")) if eff["merge"] else "-"
        verdict, rule = git_rules.check(grants.repo_identity(url), "merge", pr["baseRefName"])
        if verdict == "deny":
            gates.append(f"git rule ({rule}) denies this merge; no grant overrides it")
        elif verdict == "ask" and not eff["merge"]:
            if seen["ask"] and grants.yes("peek", session(), url):
                use_yes = True
            else:
                why = grants.park(session(), url) if seen["ask"] else "no-ask"
                gates.append(f"no merge grant for {run.task} or its pack (owner: allow merge {run.task})" + (f" ({why})" if why else " or reply yes"))
        gates += [] if c in run.allowed() else ["repo is not the run's code_repo: or in its Repos row"]
        if c is not None and peer.required(c) and not (fetch(c, pr) and peer.stamp_ok(c, pr["headRefOid"], pr["baseRefName"])):
            gates.append(f"no peer review stamp for {pr['headRefOid'][:9]} (agents.peerRequired)")
        gates += [v for v in [verified(run, pr)] if v]
    if gates:
        return refuse(run, url, seen, gates)
    if use_yes and not grants.yes("take", session(), url):
        return refuse(run, url, seen, ["the owner's yes for this merge is gone (used or older than 10 minutes)"])
    info = gh(["repo", "view", URL.match(url).group(2), "--json", REPO_FIELDS], url)
    allowed = [(name, flag) for name, flag, field in METHODS if info.get(field) is True]
    method = next((f for n, f in allowed if n == info.get("viewerDefaultMergeMethod")), allowed[0][1] if allowed else None)
    if not method:
        raise Fail("the repo allows no merge method")
    gh(["pr", "merge", url, method, "--match-head-commit", pr["headRefOid"]], url, want_json=False)
    return after_merge(run, url, pr, hub, scope, c, info)


def after_merge(run: Run, url: str, pr: dict, hub: bool, scope: str, c: Path | None, info: dict) -> int:
    """The merge call returned 0: record it and tell the owner first; later steps only report, never refuse."""
    try:
        after = gh(["pr", "view", url, "--json", "state,mergeCommit"], url)
        sha, state = (after.get("mergeCommit") or {}).get("oid") or "-", after.get("state")
    except Fail as e:
        sha, state = "-", f"unknown ({e})"
    run.append(f"Merged: {url} {sha} {now()}" + ("" if hub else f" grant={scope}"))
    if not hub and not run.notify(f"merged {url} under grant {scope}", f"merged-{key(url)}",
                                  f"task: {run.task}\nmerge commit: {sha}\n"):
        run.append(f"Note: merge notice failed for {url}")
    notes = [] if state == "MERGED" else [f"PR state after the merge call: {state}"]
    branch = pr["headRefName"]
    if reserved(run, c, branch, info):
        notes.append(f"remote branch {branch} kept: default, integration or protected")
    else:
        try:
            gh(["api", "-X", "DELETE", f"repos/{URL.match(url).group(2)}/git/refs/heads/{urllib.parse.quote(branch, safe='/')}"],
               url, want_json=False)
            notes.append(f"remote branch {branch} deleted")
        except Fail as e:
            notes.append(f"remote branch {branch} not deleted ({e})")
    wt = worktree_of(c, branch) if c else None
    notes += [f"local branch {branch} stays: checked out in worktree {wt}"] if wt else []
    print(f"merged {url} ({'hub' if hub else 'code, under grant ' + scope}): {sha}; {'; '.join(notes)}")
    return 0


def refuse(run: Run, url: str, seen: dict, gates: list[str]) -> int:
    """A code PR waits for the owner (`Merge pending:`, one notice per PR), also when gh pr view failed and its url
    names a code repo (kind_before_view; branch `-`). A hub refusal, or one whose kind stays unknown, is never the
    owner's (D6): no line, no notice; the closeout fixes and retries, then parks it with a note."""
    gate = "".join(ch if ch.isprintable() else " " for ch in "; ".join(gates))[:400]  # one state.md line
    if seen["hub"] is not False:
        print(f"refused {url} ({'hub' if seen['hub'] else 'kind unknown'}): {gate}\n"
              f"Fix it and run at pr merge again (once); then park it with a Note: line.")
        return 3
    line = f"{url} {seen['branch']} {gate}"
    if run.pending().get(url) != line:
        run.append(f"Merge pending: {line}")
    run.notify(f"Merge waits for you: {url}", f"merge-{key(url)}", f"task: {run.task}\nbranch: {seen['branch']}\ngate: {gate}\n")
    print(f"refused {url} (code): {gate}\n"
          f"Not a stop: `Merge pending:` is in state.md and the owner is notified. Work that needs this PR goes on from "
          f"its branch: at pr stack {url} --branch <next> --task {run.task}, and its PR uses "
          f"{seen['branch'] if seen['branch'] != '-' else 'the PR branch'} as base.")
    return 3


def record_merged(run: Run, url: str, pr: dict) -> int:
    if not run.merged(url):
        run.append(f"Merged: {url} {(pr.get('mergeCommit') or {}).get('oid') or '-'} {pr.get('mergedAt') or now()}")
    print(f"merged {url}")
    return 0


def cmd_status(run: Run) -> int:
    waiting = 0
    for url, line in run.pending().items():
        try:
            pr = view(url)
        except Fail as e:
            pr = {"state": f"unknown ({e})"}
        if pr["state"] == "MERGED":
            record_merged(run, url, pr)
        else:
            waiting += 1
            print(f"pending {line}")
    print(f"{waiting} merge(s) wait for the owner" if waiting else "no merge waits")
    return 3 if waiting else 0


# ---- stacking (D7) ------------------------------------------------------------------------------

def cmd_stack(run: Run, url: str | None, branch: str, mode: str) -> int:
    if not plain_branch(branch):
        raise Fail(f"{branch!r} is not a plain branch name (no refs/, heads/, tags/, notes/, remotes/, origin/ path, HEAD or @)")
    if mode != "new":
        line = next((x.split() for x in reversed(run.lines("Stack:")) if x.split()[:1] == [branch] and len(x.split()) >= 4), None)
        if not line:
            raise Fail(f"{branch} is not a stacked branch of this run (no `Stack: {branch} …` line in state.md)")
        _, url, _, base_sha = line[:4]
    c = checkout_for(run, url)
    if c is None or c not in run.allowed():
        raise Fail(f"no local checkout of {url} among the run's repos")
    if not plain_branch(branch, c):
        raise Fail(f"{branch!r} starts with a remote name of {c}: not a plain branch name")
    info = gh(["repo", "view", URL.match(url).group(2), "--json", REPO_FIELDS], url)
    if reserved(run, c, branch, info):
        raise Fail(f"refused: {branch} is the default, integration or a protected branch (or the default is unknown)")
    default = info["defaultBranchRef"]["name"]
    if mode == "new":
        pr = view(url)
        if not fetch(c, pr) or not git_ok(c, "branch", branch, pr["headRefOid"]):
            raise Fail(f"cannot fetch {pr['headRefOid'][:9]} or create {branch} in {c} (does it exist already?)")
        run.append(f"Stack: {branch} {url} {pr['headRefName']} {pr['headRefOid']}")
        print(f"created {branch} at {pr['headRefOid'][:9]} in {c}\nOpen its PR on the pending branch: "
              f"gh pr create --base {pr['headRefName']} --head {branch}")
        return 0
    if mode == "rebase":
        pr = view(url)
        if pr["state"] != "MERGED":
            print(f"{url} is not merged yet: nothing to rebase")
            return 3
        if not git_ok(c, "fetch", "-q", "origin", default):
            raise Fail(f"cannot fetch origin/{default}: the rebase would land on a stale base")
        upstream = pr["headRefOid"] if git_ok(c, "merge-base", "--is-ancestor", pr["headRefOid"], branch) else base_sha
        return rebase_in_temp_worktree(run, c, branch, default, upstream)
    # --push: with lease, through the push hook exactly as an agent's Bash call meets it
    git_ok(c, "fetch", "-q", "origin", branch)
    lease = peer._git_out(c, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}") or ""
    if not re.fullmatch(r"[0-9a-f]{40}", lease):
        raise Fail(f"origin has no {branch} to lease against: push it once without force")
    # the destination is pinned to a branch; the push hook accepts exactly this shape
    refspec = [f"--force-with-lease=refs/heads/{branch}:{lease}", "origin", f"{branch}:refs/heads/{branch}"]
    cmd = "git push " + " ".join(refspec)
    hook = Path(__file__).resolve().parents[1] / "hooks" / "block-dangerous-git.sh"
    payload = json.dumps({"cwd": str(c), "session_id": os.environ.get("CLAUDE_CODE_SESSION_ID", ""),
                          "tool_input": {"command": cmd}})
    gate = subprocess.run(["bash", str(hook)], input=payload, capture_output=True, text=True, timeout=60)
    if gate.returncode != 0:
        print(f"the push gate refused `{cmd}`: {gate.stderr.strip()[:300]}")
        return 3
    if not git_ok(c, "push", "-q", *refspec):
        raise Fail(f"{cmd} failed (the remote moved since the lease, or no access)")
    print(f"pushed {branch} with lease")
    return 0


def rebase_in_temp_worktree(run: Run, c: Path, branch: str, default: str, upstream: str) -> int:
    """Never in the main checkout: a temporary worktree holds the rebase and goes away, also on failure."""
    wt = Path(tempfile.mkdtemp(prefix="at-stack-")) / "wt"
    if not git_ok(c, "worktree", "add", "-q", str(wt), branch):
        shutil.rmtree(wt.parent, ignore_errors=True)
        raise Fail(f"cannot check {branch} out in a temporary worktree (checked out elsewhere? rebase it there)")
    try:
        if not git_ok(wt, "rebase", "-q", "--onto", f"origin/{default}", upstream):
            git_ok(wt, "rebase", "--abort")  # our own worktree's rebase, started just now
            raise Fail(f"rebase of {branch} onto origin/{default} failed and was aborted; resolve it by hand")
    finally:
        git_ok(c, "worktree", "remove", "--force", str(wt))
        shutil.rmtree(wt.parent, ignore_errors=True)
    print(f"rebased {branch} onto origin/{default}. Run the checks on it, then: at pr stack --push {branch} --task {run.task}")
    return 0


def main(argv: list[str]) -> int:
    opts, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i] in ("--task", "--state", "--branch", "--rebase", "--push", "--wait-max") and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            if argv[i] != "--no-ask":
                pos.append(argv[i])
            i += 1
    try:
        if not pos or "--task" not in opts or not re.fullmatch(r"[0-9]+", opts.get("--wait-max", "600")):
            raise SystemExit(USAGE)
        if int(opts.get("--wait-max", "600")) > WAIT_MAX:
            raise SystemExit(f"--wait-max is at most {WAIT_MAX} seconds\n{USAGE}")
        if len(pos) == 2 and not URL.match(pos[1]):
            raise SystemExit(f"{pos[1]!r} is not a PR url (https://<host>/<owner>/<repo>/pull/<n>)\n{USAGE}")
        run = Run(opts["--task"], opts.get("--state"))
        if pos[0] == "merge" and len(pos) == 2:
            return cmd_merge(pos[1], run, float(opts.get("--wait-max", "600")), "--no-ask" not in argv)
        if pos[0] == "status" and len(pos) == 1:
            return cmd_status(run)
        if pos[0] == "stack" and len(pos) == 2 and "--branch" in opts:
            return cmd_stack(run, pos[1], opts["--branch"], "new")
        if pos[0] == "stack" and len(pos) == 1 and ("--rebase" in opts) != ("--push" in opts):
            mode = "rebase" if "--rebase" in opts else "push"
            return cmd_stack(run, None, opts["--" + mode], mode)
        raise SystemExit(USAGE)
    except SystemExit as e:
        print(f"at: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"at pr: {e}", file=sys.stderr)
        return 1
