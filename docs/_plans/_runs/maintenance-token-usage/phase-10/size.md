# Size — maintenance-token-usage scoped offline implementation · BASE 825f1d120081a3651afd208701a11a5479068f7a → working tree

| File | Before | After | Net | Kind |
|---|---|---|---|---|
| scripts/tests/test_task_provider_profile.py | 0 | 1119 | +1119 (new) | test |
| plugins/agents-tasks/skills/task-ledger/scripts/maintenance_check.py | 0 | 515 | +515 (new) | code |
| plugins/agents-tasks/skills/task-ledger/scripts/maintenance_restore.py | 0 | 474 | +474 (new) | code |
| plugins/agents-core/lib/task_native_usage.py | 0 | 469 | +469 (new) | code |
| scripts/tests/manual/maintenance-replay/replay.py | 0 | 346 | +346 (new) | test |
| scripts/tests/test_native_usage.py | 0 | 346 | +346 (new) | test |
| plugins/agents-core/lib/task_provider_profile.py | 0 | 310 | +310 (new) | code |
| plugins/agents-tasks/skills/task-ledger/scripts/maintenance_handoff.py | 0 | 310 | +310 (new) | code |
| scripts/tests/test_maintenance_check.py | 0 | 285 | +285 (new) | test |
| scripts/tests/test_task_report.py | 196 | 468 | +272 | test |
| plugins/agents-core/lib/task_usage.py | 0 | 261 | +261 (new) | code |
| scripts/tests/replay_maintenance_restore.py | 0 | 259 | +259 (new) | test |
| scripts/tests/test_translation_usage.py | 0 | 254 | +254 (new) | test |
| scripts/tests/manual/codex-inventory/probe.py | 0 | 245 | +245 (new) | test |
| plugins/agents-core/lib/task_report.py | 569 | 809 | +240 | code |
| scripts/tests/manual/codex-autocompact/probe.py | 0 | 200 | +200 (new) | test |
| scripts/tests/replay_maintenance_handoff.py | 0 | 195 | +195 (new) | test |
| plugins/agents-core/lib/task_run_final.py | 282 | 468 | +186 | code |
| plugins/agents-core/lib/task_run.py | 1636 | 1819 | +183 | code |
| scripts/tests/test_task_brief.py | 127 | 281 | +154 | test |
| plugins/agents-core/lib/task_usage_compaction.py | 0 | 149 | +149 (new) | code |
| docs/_plans/maintenance-token-usage.md | 0 | 136 | +136 (new) | docs |
| plugins/agents-core/lib/context_doctor.py | 0 | 135 | +135 (new) | code |
| scripts/tests/test_study_spend.py | 0 | 131 | +131 (new) | test |
| scripts/tests/live/study_spend.py | 0 | 126 | +126 (new) | test |
| scripts/tests/manual/maintenance-replay/provider.py | 0 | 111 | +111 (new) | test |
| scripts/tests/test_task_usage_compaction.py | 0 | 96 | +96 (new) | test |
| plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py | 469 | 564 | +95 | code |
| scripts/tests/test_translation_decision.py | 0 | 95 | +95 (new) | test |
| plugins/agents-core/lib/at.py | 2067 | 2159 | +92 | code |
| scripts/tests/fixtures/translation_decision.py | 0 | 84 | +84 (new) | test |
| scripts/tests/test-at.sh | 2723 | 2806 | +83 | test |
| scripts/tests/test_task_run.py | 921 | 1004 | +83 | test |
| plugins/agents-core/skills/execute-plan/references/runtime-codex.md | 87 | 164 | +77 | docs |
| plugins/agents-core/lib/task_run_evidence.py | 64 | 136 | +72 | code |
| scripts/tests/manual/maintenance-replay/sample.json | 0 | 66 | +66 (new) | fixture |
| plugins/agents-core/lib/task_report_inputs.py | 0 | 64 | +64 (new) | code |
| README.md | 244 | 307 | +63 | docs |
| docs/_plans/codex-maintenance-supervisor.md | 0 | 52 | +52 (new) | docs |
| scripts/tests/manual/maintenance-replay/README.md | 0 | 52 | +52 (new) | test |
| plugins/agents-core/lib/sup_ask.py | 633 | 679 | +46 | code |
| scripts/tests/test_sup_tick.py | 464 | 509 | +45 | test |
| plugins/agents-core/skills/execute-plan/references/run-state.md | 412 | 454 | +42 | docs |
| scripts/tests/run-all.sh | 93 | 131 | +38 | test |
| scripts/tests/manual/codex-inventory/REPLAY.md | 0 | 33 | +33 (new) | test |
| scripts/tests/test_task_usage_distribution.py | 0 | 32 | +32 (new) | test |
| scripts/tests/manual/codex-autocompact/REPLAY.md | 0 | 29 | +29 (new) | test |
| plugins/agents-core/lib/peer.py | 587 | 615 | +28 | code |
| scripts/tests/test_sup_digest.py | 380 | 406 | +26 | test |
| scripts/tests/manual/codex-autocompact/run.sh | 0 | 23 | +23 (new) | test |
| scripts/tests/manual/codex-inventory/run.sh | 0 | 23 | +23 (new) | test |
| scripts/tests/test_run_watch.py | 645 | 668 | +23 | test |
| scripts/tests/fixtures/translation-decision.json | 0 | 21 | +21 (new) | fixture |
| plugins/agents-core/lib/sup_tick.py | 688 | 703 | +15 | code |
| plugins/agents-core/lib/task_usage_distribution.py | 0 | 15 | +15 (new) | code |
| docs/meta/review-convergence-pilot.md | 37 | 50 | +13 | docs |
| scripts/tests/manual/maintenance-replay/git_fault.sh | 0 | 11 | +11 (new) | test |
| plugins/agents-core/lib/review_policy.py | 372 | 381 | +9 | code |
| scripts/tests/live/review-convergence-pilot.py | 233 | 241 | +8 | test |
| scripts/tests/test_sup_watch.py | 754 | 762 | +8 | test |
| plugins/agents-core/hooks/tests/test-hooks.sh | 2023 | 2028 | +5 | test |
| scripts/tests/fixtures/fake-harness.py | 107 | 111 | +4 | test |
| plugins/agents-core/lib/sup_digest.py | 733 | 736 | +3 | code |
| plugins/agents-core/lib/checkout_readiness.py | 72 | 74 | +2 | code |
| plugins/agents-tasks/skills/supervise/SKILL.md | 176 | 178 | +2 | docs |
| plugins/agents-core/lib/task_lanes.py | 359 | 358 | -1 | code |
| plugins/agents-core/skills/execute-plan/SKILL.md | 499 | 500 | +1 | docs |
| plugins/agents-tasks/skills/supervise/assets/supervisor.md | 99 | 100 | +1 | docs |
| scripts/tests/manual/codex-autocompact/high.json | 0 | 1 | +1 (new) | fixture |
| scripts/tests/manual/codex-autocompact/low.json | 0 | 1 | +1 (new) | fixture |

Total: +9332 / −340, 70 files. Code net +3672 (23 files). Test net +4844 (34 files). Docs net +387 (9 files). Fixture net +89 (4 files).
Flagged: maintenance_check.py (new, 515), maintenance_restore.py (new, 474), task_native_usage.py (new, 469), task_provider_profile.py (new, 310), maintenance_handoff.py (new, 310), task_usage.py (new, 261), task_report.py (+42 %, +240), task_run_final.py (+65 %, +186), task_usage_compaction.py (new, 149), context_doctor.py (new, 135), task_run_evidence.py (+112 %, +72), code net +3672 ≥ 300

This range excludes the ten release-only manifest edits and the run evidence. The plan called for a fresh scope decision above 24 files. The resumed work split the changed paths by separately reviewed outcomes, with the original implementation commits retained. Any future rollout can take these boundaries independently.

| Flagged source | Review boundary |
|---|---|
| task_native_usage.py | Verify native session ownership, bound reads to enrolled local files and prevent overlap with scripted totals. Phases 4–5. |
| maintenance_restore.py | Limit local source reads and distinguish historical review, current validity, owner holds and dependency waits. Phase 6. |
| maintenance_check.py | Prove a matching earlier check from bounded committed receipts and inputs, including typed and legacy evidence. Phases 7–8. |
| maintenance_handoff.py | Reuse unchanged local observations for the specifically selected checkouts, with external storage confinement. Phase 7. |
| task_provider_profile.py | Restrict the existing serial driver to opted-in ordinary content and typed checks before any new reviewer or commit. Phase 8. |
| task_usage.py, task_report.py, task_run_evidence.py | Link dispatch identity to local usage, preserve unknowns and distinguish current final status. Phases 3–5 and 8. |
| task_usage_compaction.py | Account for observed local boundaries without double-counting or attributing foreign rows. Phase 4. |
| context_doctor.py | Bound context settings reads and report what controls capacity, threshold and safe-boundary fallback. Phase 9. |

The tests exercise the supported public commands with synthetic local inputs. The separate manual probes are optional. The evidence provides no measured cost reduction for unobserved routes.
