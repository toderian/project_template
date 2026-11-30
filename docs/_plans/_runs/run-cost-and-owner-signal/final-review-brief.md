# Final whole-task review brief

Repo: /home/vi/work/repos/project_template (agents-template plugin marketplace: skills, hooks, the `at` CLI). Read-only.

Goal of the task: make long agent runs cheaper and the owner's signal visible:
1. an owner question on a `Run: WAITING` stop notifies the owner once (`Needs you:` line); `at doctor` warns when notifications are off;
2. `at task status` and a status-line indicator answer "what is the status" without a model turn;
3. a run with no supervisor hands off past a context budget (context-guard hook, `Run: HANDOFF`);
4. the SubagentStop hook saves a reply to its `Report:` path so the orchestrator never retypes reports;
5. long jobs get a schedule, shared resources a lease (`at lease run`);
6. docs-only phases get one reviewer.

Diff: docs/_plans/_runs/run-cost-and-owner-signal/final-diff.patch (= `git diff 8c6b2a0 HEAD -- plugins scripts README.md`).

Review the whole diff as one change, unanchored: correctness bugs, interactions between the pieces (run-guard.sh Stop branches order, context-guard + run_watch + supervisor, require-subagent-status save + status gate, at.py run-guard subcommands), fail-open behaviour of every hook, harness neutrality (Claude Code and Codex hooks.codex.json), cost on ordinary tool calls, docs that now contradict each other, tests that pass with the code reverted. Consequence checklist: callers of every changed function, new reachable paths, failure paths, persisted data. You may run `bash plugins/agents-core/hooks/tests/test-hooks.sh` and `bash scripts/tests/test-at.sh`. Do not edit files.

Reply in the reviewer report shape: findings numbered [C]/[I]/[M] with file:line and a concrete failing case, then the `## Status:` block with `Verdict: PASS|FAIL`. Under 50 lines.
