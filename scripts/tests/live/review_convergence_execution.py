"""Opt-in live completion of two small documentation tasks in disposable pilot worktrees."""
import concurrent.futures
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import review_policy
from review_trace import driver_trace
import task_run

CORE = Path(task_run.__file__).resolve().parents[1]
AT = str(CORE / "bin/at")


def command(cwd, *argv, timeout=360):
    result = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        # Logs kept out of the portable metrics; show the actual failed command to the operator.
        raise RuntimeError(f"{' '.join(map(str, argv))}: {(result.stderr + result.stdout)[-1400:]}")
    return result.stdout.strip()


def git(repo, *args):
    return command(repo, "git", *args)


def words(checkout):
    text = (checkout / "pilot/summary.txt").read_text()
    if len(text.split()) != 7:
        raise ValueError(f"{checkout}: expected seven words, got {len(text.split())}")


def seed(checkout):
    folder = checkout / "pilot"
    folder.mkdir(exist_ok=True)
    (folder / "summary.txt").write_text("The release checklist has five fields.\n")
    (folder / "acceptance.txt").write_text("Summary contains seven words.\n")


def archive(cwd, task):
    path = next((cwd / "docs/tasks_manager/_todos").glob(task + "-*.md"))
    text = path.read_text().replace("- [ ]", "- [x]").replace("| Status | open |", "| Status | done |")
    if "## Completion summary" not in text:
        text += "\n## Completion summary\n\nIndependent review passed. Fresh word count: 7.\n"
    path.write_text(text)
    command(cwd, AT, "task", "run-state", "check", task, "--final")
    command(cwd, AT, "task", "archive-evidence", task)
    archived = path.parent.parent / "_todos_archived" / path.name
    archived.parent.mkdir(exist_ok=True)
    path.rename(archived)
    shutil.rmtree(path.parent.parent / "_runs" / task)
    git(cwd, "add", "--sparse", "-A", "--", "docs/tasks_manager/")
    git(cwd, "commit", "-qm", f"chore: {task} closeout")
    return archived.relative_to(cwd)


def strict_task(root, hub, code):
    started = time.monotonic()
    task = "PILOT-901"
    cwd = hub.parent / "hub-pilot-901"
    run = cwd / "docs/tasks_manager/_runs" / task
    criterion = next((cwd / "docs/tasks_manager/_todos").glob(task + "-*.md"))
    base = git(cwd, "rev-parse", "HEAD")
    code_base = git(code, "rev-parse", "HEAD")
    command(cwd, AT, "task", "run-state", "init", task, "--base", base, "--runtime", "claude",
            "--code-repo", str(code), "--branch", "task/" + task)
    seed(code)
    adapter = task_run.Harness("claude", code, CORE, None, None, None, root / "strict-worker.log", 120, 1)
    adapter.run("implementer", "In the disposable pilot fixture, edit only pilot/summary.txt to meet "
                "pilot/acceptance.txt. Read both. Keep a meaningful statement about the release checklist. "
                "Return Status: DONE and changed path. Leave Git commits to the driver.", writable=True)
    words(code)
    implemented = time.monotonic()

    expected = ("Review only pilot/summary.txt and pilot/acceptance.txt in the disposable fixture, independently checking "
                "the word count and requested meaning. Use your normal reviewer contract. Emit each Status, Verdict and "
                "Findings heading exactly once, with supporting evidence beneath them. If a criterion fails, return FAIL "
                "with its finding. You may read the files; the execution worker runs checks. Do not edit.")
    phase = review_policy.resolve(code, cwd, gate="phase", caller="claude", code_rev=code_base, hub_rev=base)
    phase_dir = run / "phase-1"
    phase_dir.mkdir(exist_ok=True)
    before = review_policy.coverage(phase, criterion)
    def inspect(perspective):
        begin = time.monotonic()
        reply, _ = adapter.run("reviewer", f"Assigned perspective: {perspective}. " + expected, writable=False)
        report = phase_dir / f"review-{perspective}.md"
        report.write_text(reply)
        review_policy.record(phase, phase_dir, perspective, "claude", report, criterion, before=before, dedicated=True)
        return time.monotonic() - begin
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        reviewer_seconds = sum(pool.map(inspect, ("spec", "quality")))
    final = review_policy.resolve(code, cwd, gate="final", caller="claude", code_rev=code_base, hub_rev=base)
    before = review_policy.coverage(final, criterion)
    brief = root / "final-brief"
    brief.write_text(expected)
    report = run / "final-review-peer.md"
    peer_started = time.monotonic()
    command(code, AT, "peer", "run", "--from", "claude", "--role", "reviewer", "--gate", "final",
            "--brief", str(brief), "--out", str(report), "--timeout", "120")
    review_policy.record(final, run, "quality", "codex", report, criterion, before=before)
    reviewer_seconds += time.monotonic() - peer_started
    words(code)
    git(code, "add", "--sparse", "--", "pilot")
    git(code, "commit", "-qm", f"docs: {task} correct the summary")
    code_tip = git(code, "rev-parse", "HEAD")
    state = task_run.State(run / "state.md")
    state.set(1, status="committed", attempt="1", spec="PASS", quality="PASS", security="n/a", commit=code_tip)
    state.save()
    words(code)
    archived = archive(cwd, task)
    command(hub, AT, "sup", "land", task, "--profile", "pilot")
    command(hub, AT, "sup", "done", "shadow", "--profile", "pilot")
    words(code)
    if code_tip not in git(hub, "log", "-1", "--format=%B") or not (hub / archived).is_file():
        raise ValueError("landed strict task lost its sibling commit range or archive")
    return {"task": task, "repo": "strict-sibling", "implementers": 1, "native_phase_reviewers": 2,
            "codex_final_peer": 1, "word_count_after_landing": 7, "pack_done": True,
            "elapsed_seconds": round(time.monotonic() - started, 1),
            "setup_and_implementation_seconds": round(implemented - started, 1),
            "summed_review_seconds": round(reviewer_seconds, 1), "claude_calls_cost_usd": adapter.cost_usd,
            "codex_peer_cost_usd": None,
            "phase_commit": code_tip, "landing_commit": git(hub, "rev-parse", "HEAD")}


def solo_task(solo):
    started = time.monotonic()
    task = "PILOT-902"
    git(solo, "update-ref", "refs/heads/pilot-base", "HEAD")
    git(solo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/pilot-base")
    git(solo, "checkout", "-q", "pilot-base")
    # This pinned plan-only repository has no ledger. Install the downstream
    # seed into its disposable clone to exercise the normal task CLI end to end.
    if git(solo, "ls-tree", "HEAD", "docs/tasks_manager"):
        raise ValueError("the solo fixture expects a plan-only checkout without an existing ledger")
    git(solo, "sparse-checkout", "add", "/docs/tasks_manager/", "/docs/areas/")
    seed_docs = CORE.parent / "agents-tasks/seed/docs"
    for folder in ("tasks_manager", "areas"):
        shutil.copytree(seed_docs / folder, solo / "docs" / folder, dirs_exist_ok=True)
    areas = solo / "docs/tasks_manager/_areas.md"
    areas.write_text(areas.read_text() + "| pilot | PILOT | Disposable pilot tasks. | ../areas/pilot.md |\n")
    seed(solo)
    target = solo / "docs/tasks_manager/_todos" / (task + "-D_docs.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"""| Field | Value |
|---|---|
| Task ID | {task} |
| Type | D |
| Area | pilot |
| Status | open |
| Priority | low |
| Created | 2026-12-01T00:00:00 |
| Updated | 2026-12-01T00:00:00 |
| Source | add-task |

## Correct the pilot summary

### Phases

#### Phase 1: Correct the summary
Files: pilot/summary.txt
Checks: wc -w pilot/summary.txt
- [ ] Edit only pilot/summary.txt to contain a meaningful seven-word statement about the release checklist.

### Acceptance criteria

- [ ] The summary contains seven words, matching pilot/acceptance.txt.
""")
    command(solo, AT, "ledger", "sync")
    command(solo, AT, "ledger", "check")
    git(solo, "add", "--sparse", "--", "docs/tasks_manager/", "docs/areas/", "pilot")
    git(solo, "commit", "-qm", "seed harmless solo task")
    cwd = Path(command(solo, AT, "sup", "worktree", task))
    argv = (AT, "task", "run", task, "--harness", "codex", "--mode", "small", "--timeout", "120",
            "--max-rounds", "1", "--check", "test -s pilot/acceptance.txt && test -s pilot/summary.txt")
    command(cwd, *argv)
    records = cwd / "docs/tasks_manager/_runs" / task
    def dispatches():
        return driver_trace(json.loads(p.read_text()) for p in records.glob("*/dispatches/*.json"))
    first = dispatches()
    initial = [json.loads(p.read_text()) for p in records.glob("*/dispatches/*.json")]
    command(cwd, *argv)
    if not first or dispatches() != first:
        raise ValueError("unchanged solo replay dispatched a duplicate worker")
    words(cwd)
    archive(cwd, task)
    command(solo, AT, "sup", "land", task)
    words(solo)
    return {"task": task, "repo": "solo", "recorded_dispatches": len(first),
            "unchanged_replay_extra_dispatches": 0, "word_count_after_landing": 7, "landed": True,
            "elapsed_seconds": round(time.monotonic() - started, 1), "codex_cost_usd": None,
            "summed_review_seconds": round(sum(d["elapsed_seconds"] for d in initial if d["role"] == "reviewer"), 1),
            "landing_commit": git(solo, "rev-parse", "HEAD")}


def standalone_plan(root, repo):
    """Run the documented native plan-only convention, then fast-forward the local destination."""
    started = time.monotonic()
    slug = "pilot-summary"
    git(repo, "sparse-checkout", "add", "/docs/_plans/pilot-summary.md", "/docs/_plans/_runs/pilot-summary/")
    git(repo, "checkout", "-qb", "pilot-plan-base")
    if git(repo, "ls-tree", "HEAD", "docs/tasks_manager"):
        raise ValueError("the standalone plan pilot requires a checkout without a ledger")
    seed(repo)
    plan = repo / "docs/_plans" / (slug + ".md")
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text("# Pilot summary correction\n\n## Phase 1: Correct the documentation summary\n\n"
                    "Edit pilot/summary.txt. Preserve the fact that the release checklist has five fields.\n\n"
                    "## Acceptance criteria\n\n- [ ] Summary contains exactly seven words.\n")
    git(repo, "add", "--sparse", "--", str(plan), "pilot")
    git(repo, "commit", "-qm", "seed harmless standalone plan")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-qb", "pilot-plan-work")
    run = repo / "docs/_plans/_runs" / slug
    phase = run / "phase-1"
    phase.mkdir(parents=True)
    brief = (plan.read_text() + "\n## Orchestrator notes\nEdit only pilot/summary.txt. Leave Git to the executor.\n"
             "\n## Report contract\nReport changed path and Status: DONE.\n")
    (phase / "brief.md").write_text(brief)
    state = run / "state.md"
    state.write_text(f"---\ntask: {slug}\ntask_file: docs/_plans/{slug}.md\nruntime: codex\n"
                     f"base_rev: {base}\ncurrent_phase: 1\n---\n\n# Run ledger\n\n"
                     "| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |\n"
                     "|---|---|---|---|---|---|---|---|---|\n"
                     "| 1 | implementing | 1 | — | — | n/a | 0 | — | codex |\n")
    adapter = task_run.Harness("codex", repo, CORE, None, None, None, root / "plan-worker.log", 120, None)
    reply, _ = adapter.run("implementer", brief, writable=True)
    words(repo)
    (phase / "report.md").write_text(reply)
    prompt = ("Independently read docs/_plans/pilot-summary.md, pilot/summary.txt and pilot/acceptance.txt. "
              "Verify the requested content and word count against the source files. "
              "The execution worker will check off the plan after review. Do not write files. Return plain Markdown. "
              "For success use exactly these separate heading lines followed by evidence, without quotes or code fences:\n"
              "## Status: DONE\n## Verdict: PASS\n## Findings: 0 (C:0 I:0 M:0)\n\n"
              "On failure return FAIL with concrete findings instead.")
    reviewer_seconds = 0
    for gate, directory in (("phase", phase), ("final", run)):
        decision = review_policy.resolve(repo, repo, code_rev=base, hub_rev=base, gate=gate, caller="codex")
        before = review_policy.coverage(decision, plan)
        begin = time.monotonic()
        reply, _ = adapter.run("reviewer", prompt, writable=False)
        reviewer_seconds += time.monotonic() - begin
        report = directory / "review.md"
        report.write_text(reply)
        if not review_policy.passed(report):
            raise ValueError(f"{gate} standalone review returned non-passing evidence: {reply[-700:]}")
        review_policy.record(decision, directory, "quality", "codex", report, plan, before=before)
        if review_policy.missing(decision, directory, plan):
            raise ValueError("standalone plan lacks required review evidence")
    words(repo)
    git(repo, "add", "--sparse", "--", "pilot/summary.txt")
    git(repo, "commit", "-qm", "docs: correct standalone pilot summary")
    change = git(repo, "rev-parse", "HEAD")
    plan.write_text(plan.read_text().replace("- [ ]", "- [x]") +
                    f"\n## Completion summary\n\nVerified seven words. Phase commit {change}. "
                    "Phase and final review reports are in the plan run directory.\n")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state.write_text(state.read_text().replace("implementing | 1 | — | —", "committed | 1 | PASS | PASS")
                     .replace("0 | — | codex", f"0 | {change} | codex") + f"\nVerified: PASS {stamp}\n")
    git(repo, "add", "--sparse", "--", str(plan), str(run))
    git(repo, "commit", "-qm", "docs: close standalone pilot plan with review evidence")
    git(repo, "checkout", "-q", "pilot-plan-base")
    git(repo, "merge", "--ff-only", "pilot-plan-work")
    words(repo)
    receipt = json.loads(next((run / "review-evidence").glob("*.json")).read_text())
    if (repo / "docs/tasks_manager").exists() or "Verified: PASS" not in state.read_text() or (
            receipt["coverage"] != review_policy.coverage(decision, plan) or not review_policy.passed(report)):
        raise ValueError("standalone plan lost its ledger-free closeout")
    return {"plan": slug, "implementers": 1, "read_only_reviewers": 2, "ledger_installed": False,
            "word_count_after_landing": 7, "local_fast_forward": True, "phase_commit": change,
            "elapsed_seconds": round(time.monotonic() - started, 1), "codex_cost_usd": None,
            "summed_review_seconds": round(reviewer_seconds, 1),
            "landing_commit": git(repo, "rev-parse", "HEAD")}


def complete(root, hub, pack_wt, solo, plan):
    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = (pool.submit(strict_task, root, hub, pack_wt), pool.submit(solo_task, solo),
                pool.submit(standalone_plan, root, plan))
        results, errors = [], []
        for job in concurrent.futures.as_completed(jobs):
            try:
                result = job.result()
            except Exception as exc:
                errors.append(str(exc))
            else:
                results.append(result)
                print(json.dumps(result), file=sys.stderr)
        if errors:
            raise ValueError("pilot failed: " + "\n".join(errors))
    return {"elapsed_seconds": round(time.monotonic() - started, 1), "tasks": results}
