---
task: subagent-token-efficiency
task_file: docs/_plans/subagent-token-efficiency.md
runtime: claude
mode: normal
mode_reason: text-only phases plus one small at.py change
base_rev: ffb45c4
branch: master
work_mode: default-branch
autonomy: L1
current_phase: 1
updated: 2026-12-05T00:12:56
---
# Run ledger — subagent-token-efficiency

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 1 | PASS | PASS | — | 0 | e574415 | — |
| 2 | committed | 1 | PASS | PASS | — | 0 | dcabff1 | — |
| 3 | committed | 1 | PASS | PASS | — | 0 | 1ab0eaa | — |
| 4 | committed | 1 | PASS | PASS | — | 0 | 6b92e00 + 2643553 | — |

Note: wave 1: lane A = phase 1 (P1); lane B = phase 2 (P2); lane C = phase 4 (P4)
Note: wave 2: phase 3 (P3)
Note: merge order: phase 1, phase 2, phase 3 (all edit plugins/agents-core/skills/dispatch-first/SKILL.md)
Decision: committed the owner-requested connector deny rules before the wave base so the 1.27.0 release carries them
Note: lane a: /home/vi/work/vitalii/repos/project_template-lanes/lane-a, branch master-lane-a, base ffb45c4
Note: lane b: /home/vi/work/vitalii/repos/project_template-lanes/lane-b, branch master-lane-b, base ffb45c4
Note: lane c: /home/vi/work/vitalii/repos/project_template-lanes/lane-c, branch master-lane-c, base ffb45c4
Note: Phase 4 implemented ec3a67e on master-lane-c (at.py +33 net, test-at.sh +10); checks build --check ok, run-all ok.
Note: P2 probe: execution-worker plain shell task 13,293 tokens total (≤18k).
Note: Phase 1 committed e574415 (review PASS, 2 minor: rule-1 length read as lines; exit-1 meaning note folded into P3).
Note: Phase 2 committed dcabff1 (review PASS, 1 minor).
Decision: P2 card body unchanged — the P4 diff execution-worker (plain shell task, 13,695 tokens, 1 tool use) replied with a clean ## Status: DONE, so the plain-task risk did not occur.
Note: Phase 4 committed 6b92e00 + fix 2643553 (review PASS, 3 minor; fix round 1 pinned CLAUDE_CONFIG_DIR in the test; findings 2-3 accepted non-blocking).
Note: Phase 3: net +7 lines over four files (shape allowed +12); review PASS, 2 minor non-blocking findings in phase-3/review.md.
Decision: the brief line is not injected by lib/task_run.py prompt builders (outside the P3 fence; the orchestrator passes it with --note). Follow-up after release, not part of 1.27.0.
Note: Final review: PASS, 5 minor non-blocking findings (final-review.md).
Decision: follow-ups after 1.27.0, not blocking: (1) inject the brief line in lib/task_run.py prompt builders or reword briefs.md:34 as a --note; (2) install_record_behind: skip a record whose version is not numeric; (3) add a malformed-JSON case to the drift test; (4) wrap the long lines in briefs.md, context-budget.md, subagent-protocol; (5) allow ListAgents in hooks/coordinator-tools.sh if it is missing from the allowed list.
Verified: PASS 2026-12-05T22:50:52+00:00 sha256:1430f33abf97322d2db62726a805ad00f5d33a31f27c5f42bc294231564eff56
