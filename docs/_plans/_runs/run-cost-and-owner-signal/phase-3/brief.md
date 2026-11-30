# Phase 3 brief: context hand-off outside the supervisor

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan: docs/_plans/run-cost-and-owner-signal.md.
Read the plan's "Constraints" section and "### Phase 3" section in full; they are the spec (steps 1-7, Checks, Shape). Other phases are context only.

## This phase

Checklist (plan Phase 3 steps and Checks):
- [ ] Step 1: `sup_digest.last_context(transcript)` tail reader, 256 KB blocks backwards, main-thread (non-sidechain) last `usage`, returns input + cache write + cache read; None on unreadable / unknown format (Codex rollout) / no usage. Reuse whatever `worker_usage` (sup_digest.py ~324) already knows about the usage shape; do not duplicate parsing.
- [ ] Step 2: `at run-guard context --session <id> --transcript <path>`: exit 1 only when armed, not supervised (AGENTS_SUPERVISOR unset), and past `git config agents.contextBudget` (default 150000; 0 = off); exit 0 otherwise, including unknown context.
- [ ] Step 3: new hooks/context-guard.sh PostToolUse Bash: after a command that ran `git commit`, armed+unsupervised+past budget → write `<session>.ctx` in the guard dir and return the plan's text as additionalContext (with N). Repeats after each later commit while `.ctx` exists.
- [ ] Step 4: same script, PreToolUse Bash: while `.ctx` exists, a command running `at task brief` is refused (exit 2, same text on stderr); others pass.
- [ ] Step 5: run-guard.sh HANDOFF branch: armed, unsupervised, `.ctx` exists, last line `Run: HANDOFF` (same tolerant regex as supervisor_handoff) → let through, `kind=HANDOFF` in .status, notify_owner with "context full at N: run `/clear`, then `/agents-core:execute-plan <ids>`". Without `.ctx`: sent back as today. supervisor_handoff branch runs first, unchanged. No `.count` change.
- [ ] Step 6: run_watch.py: a HANDOFF status is never resumed; notify once, exit, like BLOCKED.
- [ ] Step 7: execute-plan SKILL.md context-budget paragraph (and references/run-state.md if it repeats it): name the guard and `Run: HANDOFF` for unsupervised runs too; drop "harness's own clear command" and the background `at task run` hand-off wording. Owner resumes with /clear then /agents-core:execute-plan (Decision D1 in state.md: a --watch run's watcher starts a fresh headless session instead — check whether run_watch can do that cheaply; if not, notify only and say so in the report).
- [ ] hooks.json: PreToolUse + PostToolUse Bash entries for context-guard.sh; then `python3 scripts/build.py` to regenerate hooks.codex.json (never hand-edit it).
- [ ] Tests per the plan's Checks: test_sup_digest.py for last_context (beyond first block, sidechain ignored, no usage → None, Codex rollout → None); test-hooks.sh cases listed in the plan; test_run_watch.py HANDOFF case.

Shape: context-guard.sh ≤ 70 lines; run-guard.sh HANDOFF branch ≤ 20; run_watch.py ≤ 8; tail reader ≤ 40. Hooks: bash + python3 stdlib + jq only.

## Orchestrator notes

- Work mode default-branch, autonomy L1. BASE: see state.md `Phase 3: BASE` line.
- Scope fence: plugins/agents-core/lib/sup_digest.py, plugins/agents-core/hooks/context-guard.sh (new), plugins/agents-core/hooks/hooks.json, plugins/agents-core/hooks/hooks.codex.json (generated only), plugins/agents-core/hooks/run-guard.sh, plugins/agents-core/lib/run_watch.py, plugins/agents-core/lib/at.py, plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/run-state.md, plugins/agents-core/hooks/tests/test-hooks.sh, scripts/tests/test_sup_digest.py, scripts/tests/test_run_watch.py, scripts/tests/fixtures/ (new small fixtures only).
- Hook input: PostToolUse/PreToolUse carry session_id, transcript_path, tool_input.command. Guard dir rule = at.py run_guard_dir (AGENTS_RUN_GUARD_DIR, else XDG_STATE_HOME/agents-template/run-guard, else ~/.local/state/...); marker file = <guard>/<session_id>. Look at run-guard-remind.sh / run-guard.sh for how existing hooks find the marker and call `at`.
- A hook must fail open (exit 0, no output) on any missing input, unknown transcript, or `at` error. A cheap first filter (command text contains `git commit` / `at task brief`, marker exists) must come before any python call so ordinary Bash calls cost nothing.
- Interface (from phase 1): notify_owner <KIND> in run-guard.sh dedups by cksum; add HANDOFF only if not already in its case list (it is: BLOCKED|GAVE_UP|EMPTY|DONE|HANDOFF|ASK).
- Decision lines D1-D4 in state.md apply (D4: budget default 150000).
- Do not run the whole suite; run test-hooks.sh, test_sup_digest.py, test_run_watch.py, and test-at.sh if at.py changed. Do not commit.
- Reply: your report in the implementer report shape (## Test plan first, then changes, then the `## Status:` block). Do not try to write report.md — return it as your reply.
