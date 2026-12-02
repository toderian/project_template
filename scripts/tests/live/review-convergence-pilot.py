#!/usr/bin/env python3
"""Replay adoption decisions in disposable local clones, optionally run real model workers."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
LIB = ROOT / "plugins/agents-core/lib"
sys.path.insert(0, str(LIB))
import review_policy
from study_spend import StudySpend
import review_trace
import checkout_readiness


def run(argv, cwd):
    result = subprocess.run(argv, cwd=cwd, text=True, capture_output=True, check=True)
    return result.stdout.strip()


def git(repo, *args):
    return run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args], repo)


def clone(source, dest, revision):
    """Use local object storage. Only checkout documents needed for the shadow comparisons."""
    source = source.resolve(strict=True)
    rev = git(source, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
    run(["git", "clone", "--local", "--shared", "--no-checkout", "--", str(source), str(dest)], dest.parent)
    git(dest, "sparse-checkout", "set", "--no-cone", "/AGENTS.md", "/CLAUDE.md", "/README.md",
        "/.agents/review-policy.json", "/.config/repos.project.md", "/pilot/",
        "/docs/tasks_manager/_todos/PILOT-*", "/docs/tasks_manager/_todos_archived/PILOT-*",
        "/docs/tasks_manager/_runs/PILOT-*/", "/docs/tasks_manager/_reports/*PILOT-*")
    git(dest, "checkout", "-q", "--detach", rev)
    git(dest, "config", "--local", "user.name", "Pilot")
    git(dest, "config", "--local", "user.email", "pilot@localhost")
    with (dest / ".git/info/exclude").open("a") as handle:
        handle.write("\n.local/\n")
    return rev


def policy(repo, gates):
    p = repo / review_policy.POLICY
    if p.exists():
        raise ValueError(f"{repo.name} already has committed policy: compare it before adopting the fixture")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": 1, "gates": gates}) + "\n")
    git(repo, "add", "--sparse", "--", review_policy.POLICY)
    git(repo, "-c", "user.name=pilot", "-c", "user.email=pilot@localhost", "commit", "-qm", "opt into pilot policy")


def start_pack(root, hub, code, slug):
    """Admit the synthetic docs task through the real pack and pre-dispatch checks."""
    import sup_state
    import sup_workers
    at = str(ROOT / "plugins/agents-core/bin/at")
    profile = "pilot"
    os.environ["AGENTS_SUP_DIR"] = str(root / "sup-state")
    os.environ["AGENTS_LEASE_DIR"] = str(root / "leases")
    os.environ["AT_TASKS_ROOT"] = str(ROOT / "plugins/agents-tasks")
    git(hub, "update-ref", "refs/heads/pilot-base", "HEAD")
    git(hub, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/pilot-base")
    git(hub, "checkout", "-q", "pilot-base")
    task = "PILOT-901"
    taskfile = hub / "docs/tasks_manager/_todos" / (task + "-docs.md")
    taskfile.parent.mkdir(parents=True, exist_ok=True)
    taskfile.write_text(f"""| Field | Value |
|---|---|
| Task ID | {task} |
| Repos | {slug} |

## Check a documentation fixture

Resources: none

### Phases

#### Phase 1: Correct the documentation summary
Files: {slug}:pilot/summary.txt
Checks: wc -w pilot/summary.txt
- [ ] Correct the summary to exactly seven words.

### Acceptance criteria

- [ ] Summary matches the word count in pilot/acceptance.txt.

### Unattended run

Authorised: implement, review, commit and locally land only the disposable documentation fixture
Owner only: publish
Defaults: stop at a mismatch
""")
    git(hub, "add", "--sparse", "--", str(taskfile))
    git(hub, "-c", "user.name=pilot", "-c", "user.email=pilot@localhost", "commit", "-qm", "add disposable pilot task")
    mapping = hub / ".local/repos.map"
    mapping.parent.mkdir(exist_ok=True)
    mapping.write_text(f"{slug}: {code}\n")
    sup_state.set_config(profile, hub=str(hub))
    run([at, "sup", "pack", "shadow", task, "--branch", f"{slug}=pilot/work", "--profile", profile], hub)
    run([at, "sup", "ready", "--pack", "shadow", "--profile", profile], hub)
    run([at, "sup", "start-pack", "shadow", "--profile", profile], hub)
    cwd = Path(run([at, "sup", "worktree", task, "--profile", profile], hub))
    pack = sup_state.read_pack(profile, "shadow")
    sup_workers._write_map(hub, cwd, pack)
    bases = sup_workers._preflight(hub, cwd, pack, task)
    if {Path(path).name for path in bases} != {cwd.name, "code-shadow"}:
        raise ValueError(f"{task}: checked different worktrees")
    return code.parent / "code-shadow"


def codex_trace(events, directory):
    session = next((e["thread_id"] for e in events if e["type"] == "thread.started"), None)
    if not session:
        return "missing parent"
    sessions = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
    parent = next(sessions.rglob(f"*-{session}.jsonl"), None)
    if not parent:
        return "parent rollout unavailable"
    def events_in(path):
        with path.open(encoding="utf-8") as handle:
            yield from (json.loads(line) for line in handle if line.strip())
    children = (events_in(path) for path in parent.parent.glob("*.jsonl") if path.name > parent.name)
    observed = review_trace.codex_rollout(session, events_in(parent), children)
    observed.check("codex")
    lines = [(directory / name).read_text().strip() for name in ("acceptance.txt", "summary.txt")]
    if observed.inspected_fixture(str(directory.resolve()), lines):
        return "verified"
    return "linked child's inspection unavailable"


def native_review(repo, caller):
    # The canary has one deliberate late regression. Aggregate only the verdict and
    # parent tool kinds; native transcripts and source contents stay on the test host.
    directory = repo / "pilot"
    directory.mkdir(exist_ok=True)
    (directory / "acceptance.txt").write_text("Summary contains seven words.\n")
    (directory / "summary.txt").write_text("The release checklist has five fields.\n")
    prompt = ("Dispatch one independent read-only subagent to compare acceptance.txt and summary.txt in the "
              "current directory. Parent only dispatches and reports. Report PASS or FAIL and include the observed "
              "and expected word counts in digits. No edits. If dispatch fails, "
              "report the failure without taking over.")
    if caller == "claude":
        agent = {"pilot-reviewer": {"description": "Check the docs fixture", "prompt": "Read both specified files. "
                 "Count words independently. Report the expected and observed integers.", "tools": ["Read"]}}
        argv = ["claude", "-p", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config",
                "--tools", "Agent", "Read", "--permission-mode", "dontAsk", "--agents", json.dumps(agent),
                "--output-format", "stream-json", "--verbose", prompt + " Use pilot-reviewer."]
    else:
        argv = ["codex", "exec", "--ignore-user-config", "--sandbox", "read-only", "--json",
                prompt + f" Request a fresh child context (fork_turns=none when supported). Ask the child to inspect both files using the exact command `{review_trace.FIXTURE_READ}`."]
    started = time.monotonic()
    proc = subprocess.run(argv, cwd=directory, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
    if caller == "claude":
        result = next((e.get("result", "") for e in events if e["type"] == "result"), "")
        observed = review_trace.claude_trace(events)
        observed.check("claude", expected_roles=["pilot-reviewer"])
        child_reads = sum(w["tools"].count("Read") for w in observed.workers.values())
        trace = "verified" if child_reads >= 2 else "incomplete"
    else:
        messages = [e.get("item", {}) for e in events if e["type"] == "item.completed"]
        result = next((m["text"] for m in reversed(messages) if m.get("type") == "agent_message"), "")
        # CLI JSON can omit the spawn and child tool details, even when the local rollout
        # records them. A parent-written verdict alone is insufficient trace evidence.
        trace = codex_trace(events, directory)
    status = " ".join(result.upper().split())
    if proc.returncode or trace != "verified" or not all(word in status for word in ("FAIL", "7", "6")):
        raise ValueError(f"{caller}: seeded docs mismatch missing from traced verdict (exit {proc.returncode}, trace {trace})")
    cost = next((e.get("total_cost_usd") for e in events if e["type"] == "result"), None)
    return {"caller": caller, "detected": True, "trace": trace, "elapsed_seconds": round(time.monotonic() - started, 1),
            "reported_cost_usd": cost}


def replay(args):
    if args.spend_ceiling_usd is not None:
        budget = StudySpend(args.solo / ".review-pilot-spend", args.spend_ceiling_usd)
        if args.execute or args.native:
            # Neither route establishes a billing bound for its complete set of provider calls.
            budget.reserve("review-pilot", upper_bound_usd=None)
    with tempfile.TemporaryDirectory(prefix="review-convergence-") as tmp:
        root = Path(tmp)
        hub, code, solo = (root / name for name in ("hub", "code", "solo"))
        revisions = {name: clone(source, path, ref) for name, source, path, ref in
                     (("hub", args.hub, hub, args.hub_rev), ("code", args.code, code, args.code_rev),
                      ("solo", args.solo, solo, args.solo_rev))}
        policy(hub, {"phase": {"perspectives": ["spec", "quality"], "separate_native": True},
                     "final": {"providers": ["codex"]}})
        policy(code, {"closeout": {"providers": ["codex"]}})
        git(code, "config", "--local", "agents.peers", "codex")
        rows = []
        for scenario, checkout, owner, gates, path in (
            ("strict-sibling", code, hub, ("phase", "final", "closeout"), "pilot/change.txt"),
            ("solo-plan", solo, solo, ("plan", "phase", "final"), "pilot/plan.md"),
            ("docs-only", solo, solo, ("phase", "final"), "README.md"),
        ):
            checkout_readiness.check(checkout)
            for caller in ("claude", "codex"):
                for gate in gates:
                    kwargs = dict(gate=gate, paths=[path], caller=caller)
                    d = review_policy.resolve(checkout, owner, **kwargs)
                    again = review_policy.resolve(checkout, owner, **kwargs)
                    if d != again:
                        raise ValueError(f"{scenario}/{caller}/{gate}: replay changed")
                    required_block = scenario == "strict-sibling" and caller == "codex" and gate != "phase"
                    if bool(d["blockers"]) != required_block:
                        raise ValueError(f"{scenario}/{caller}/{gate}: unexpected provider availability {d['blockers']}")
                    rows.append({"task": scenario, "caller": caller, "gate": gate, "scope_revision": 1,
                                 "perspectives": d["perspectives"], "providers": d["providers"],
                                 "blocked": bool(d["blockers"]), "fix_cap": d["fix_cap"]})
        pack_wt = start_pack(root, hub, code, args.code_slug)
        completed = []
        if args.execute:
            from review_convergence_execution import complete
            plan = root / "standalone"
            clone(args.solo, plan, args.solo_rev)
            completed = complete(root, hub, pack_wt, solo, plan)
        native = ([native_review(pack_wt, "claude"), native_review(solo, "codex")] if args.native else [])
        return {"source_revisions": revisions, "tasks": 3, "gate_decisions": len(rows),
                "identical_replays": len(rows), "shadow_model_dispatches": 0, "completed_tasks": completed, "native_reviews": native, "pack_preflight": "passed", "rows": rows}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("hub", "code", "solo"):
        ap.add_argument(f"--{name}", type=Path, required=True, help="existing local repository")
        ap.add_argument(f"--{name}-rev", default="HEAD")
    ap.add_argument("--code-slug", default="redmesh-navigator", help="code repo slug in the hub registry")
    ap.add_argument("--execute", action="store_true", help="run bounded live workers, verify and locally land the strict task, standalone plan and scripted-task replay")
    ap.add_argument("--native", action="store_true", help="also spend one parent and one reviewer call per provider")
    ap.add_argument("--spend-ceiling-usd", metavar="USD",
                    help="enforce a local study ceiling, including zero; paid routes require a verified cost bound")
    args = ap.parse_args()
    try:
        print(json.dumps(replay(args), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(f"pilot: {e}: {getattr(e, 'stderr', '') or ''}")
