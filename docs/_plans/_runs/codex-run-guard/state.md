---
task: codex-run-guard
task_file: docs/_plans/codex-run-guard.md
runtime: claude
mode: large
mode_reason: permission refusal (sup.py --allow-claude-files) and Stop-hook behaviour; peer implementer
implementer: codex
base_rev: fb36fa7
branch: master
work_mode: default-branch
autonomy: L1
current_phase: 2
updated: 2026-12-01T11:30:00
---
# Run ledger — codex-run-guard

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 1 | PASS | PASS | PASS | 0 | 15dc278 | codex peer |
| 2 | committed | 1 | PASS | PASS | - | 0 | d35ed09 | codex peer |
| 3 | committed | 1 | PASS | PASS | - | 0 | 1e31879 | codex peer |
| 4 | committed | 1 | - | - | - | 0 | d7239ae | orchestrator |

Note: plan without the task ledger; run directory written by hand per references/run-state.md
Decision: owner asked for a codex implementer: "could you update the plan to use codex implmeenters, so we economize claude usage"
Decision: architecture review by plan-critic on sonnet, not the strongest model — why: the owner asked to economize Claude usage; the plan is two small phases built on live probes — cost if wrong: a plan defect found later, at phase review
Note: dispatch with plugins/agents-core/bin/at (repo copy has --dangerously-bypass-hook-trust, dd97fbd); peer not enabled for review in this checkout
Phase 1: BASE fb36fa7
Note: architecture review PROCEED 3.4 (sonnet), six fixes folded into the plan's Critique history and the briefs
Phase 1: peer codex DONE (run 1 of 4), report phase-1/report.md
Phase 1: live check PASS (codex-cli 0.172.0, scratch CODEX_HOME, repo bin/at): arm exit 0, status shows the target; reply "done" → `hook: Stop Blocked`; next reply `Run: BLOCKED test complete` passed, .status kind=BLOCKED (phase-1/live-guard.log)
Phase 1: live subagent probe: a Codex subagent's end fires SubagentStop (parent session_id, agent_id set), not Stop; run-guard.sh is wired only on Stop, so an armed guard never holds a subagent — no fix needed (phase-1/live-subagent-stop.jsonl)
Phase 1: reviews: reviewer FAIL (1 I, 2 M), security PASS (5 M); run-all ok; reports saved with jq
Ruling: sec M4 (a Codex started by hand inside a Claude session runs under the Claude id, since the Claude id wins) — accepted — the rules forbid starting codex by hand; `at` children get a stripped env — cost if wrong: a hand-started Codex can arm or disarm its parent's guard
Phase 1: fix round 1 → codex peer (findings-1.md: reviewer 1-3, security M1, M2, M3, M5)
Note: Phase 1 fix 1: code net about +8 (at.py, lease.py, sup.py, task_run.py)
Phase 1: re-review 1 PASS (0 findings); run-all ok after fix 1; live check ran before fix 1 (fix 1 changed only --watch with --session, the child env and refusals, all covered by tests)
Note: handoff: next row phase 2 (status pending). The orchestrator's context passed the budget after phase 1. A fresh session resumes with agents-core:execute-plan docs/_plans/codex-run-guard.md. Phase 2: hand-write phase-2/brief.md from the plan's "### Phase 2" and Critique history fixes 3 and 5 (reuse scripts/tests/fixtures/transcripts/codex-rollout.jsonl; flip test_sup_digest.py:~220 None→240000 and test-hooks.sh:~1237 fail-open→note written; add an "info":null line; fix the last_context docstring, the context-guard.sh header, and runtime-codex.md "exits 3"/"never Run: HANDOFF"; CHANGELOG under Unreleased). Dispatch with plugins/agents-core/bin/at peer run --from claude --role implementer --state <state.md> --phase 2 (implementer: codex, owner's Decision above). Then one reviewer (docs plus small code), run-all, commit, final unanchored review, closeout.
Decision: owner added phase 3 (autocompact instead of handoff) and phase 4 (release 1.21.0): "then we should configure that in project template too", "add it to our plan, we will release it too"; codex implements phase 3 under the same implementer decision; phase 4 is the orchestrator's, and the push waits for the owner's explicit yes
Note: handoff: after phase 2, continue with phase 3 (plan §Phase 3) the same way (codex peer, one reviewer, run-all, commit), then phase 4 (release), then the final unanchored review before the push
Phase 2: BASE 69ffeb5
Phase 2: peer codex DONE (run 1 of 4), report phase-2/report.md
Phase 2: review PASS (0 C/I, 2 M); run-all ok
Ruling: phase 2 M1 (no Codex-shaped rollout without token_count in tests) — accepted — none.jsonl covers a file with no usable entry, and the null-info case covers the Codex shape — cost if wrong: none, both paths return None
Ruling: phase 2 M2 (size note said +27 net) — fixed in size.md (+22 net, within shape)
Phase 3: BASE d35ed09
Phase 3: peer codex DONE (run 1 of 4), report phase-3/report.md
Phase 3: review PASS (0 C/I, 2 M); run-all ok
Ruling: phase 3 M1 (a non-numeric agents.contextBudget keeps the 150k default even with autoCompactWindow) — accepted — an explicit value is the owner's choice; rare malformed config — cost if wrong: a HANDOFF stop where compaction would do
Ruling: phase 3 M2 (context-guard.sh over +12 net) — accepted — the post lookup moved into the shared context() — cost if wrong: none
Final review: PASS with concerns (0 C, 2 I, 2 M), final-review.md; fix wave 1 → codex peer (final-findings-1.md: I1 docs, I2 positive-int window, M3 post clears .ctx)
Ruling: final M4 (linked worktree does not see the main checkout's untracked settings.local.json) — accepted — rare; the committed settings.json is seen — cost if wrong: a 150k handoff stop in that worktree
Ruling: final note (no test-codex-live.sh line for CODEX_SESSION_ID in exec env) — accepted — the plan made it optional; phase 1 live check covered arm in a real Codex session — cost if wrong: none for this release
Final fix wave 1: codex DONE (final-report-fix-1.md); orchestrator checked the diff against final-findings-1.md: I1, I2, M3 addressed; run-all runs in the commit gate
Phase 4: BASE c716d82; CHANGELOG dated 1.21.0 — 2026-12-01 (date checked); codex-cli 0.172.0 = EXPECT_CODEX_VERSION
Decision: owner said "once done, release the new version of project template" — taken as the explicit yes to push master and v1.21.0
Phase 4: release.sh 1.21.0 ok (d7239ae, tag v1.21.0); pushed master e623d9c..d7239ae and v1.21.0; at update done; at version 1.21.0; at doctor --drift silent
Note: run complete
