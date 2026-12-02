---
task: maintenance-token-usage
task_file: docs/_plans/maintenance-token-usage.md
runtime: codex
mode: large
mode_reason: Phase 5 verifies local native session evidence.
base_rev: 825f1d120081a3651afd208701a11a5479068f7a
branch: master
work_mode: default-branch
autonomy: L1
current_phase: 5
updated: 2026-12-02T22:35:48Z
---
# Run ledger — maintenance-token-usage

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 2 | PASS | PASS | — | 0 | 2b7a454 | — |
| 2 | committed | 1 | PASS | PASS | — | 0 | 2b7a454 | — |
| 3 | committed | 3 | PASS | PASS | — | 0 | 0eeabd4 | — |
| 4 | committed | 3 | PASS | PASS | PASS | 0 | 655ab83 | — |
| 5 | reviewing | 3 | PASS | — | PASS | 0 | — | — |

Phase 1: BASE 825f1d1. Verify guard help and invalid flags preserve the watcher, qualified phase commits resolve in their named checkout, and Codex response usage supplies the latest valid context sample.
Phase 1: New regression tests against 825f1d1 reproduced destructive disarm help, a successful exit on a typo, and unknown context for a response with 32 input tokens. After integration, all 47 run-watch tests and all 24 supervisor digest tests passed.
Phase 1: Independent review found two validator defects. A checkout at an older base can omit a recorded qualified tip from final policy inputs. A slug resolving to the primary checkout can count the same repository twice when the run uses a linked worktree. Fix round 1 covers both.
Phase 1: Fix round 1 validates recorded phase history against the current checkout and resolves linked worktrees to the actual run checkout. All four QualifiedRunState regressions passed, including stale history and linked-checkout final inputs. Independent re-review passed.
Phase 2: Apply maintenance decision guidance to supervisor chat and ticks. Exercise compatible choices, evidence collection, and owner-reserved outcomes with disposable fixtures.
Phase 2: The fixture delivers shared guidance to chat and elevated questions, then exercises the queue, grants, and answers with scripted choices. It does not exercise a live Codex supervisor transport.
Phase 2: Independent review passed for the shared guidance and scripted decision routes.
Phase 3: Extend the task report's usage baseline and verify the report can read checkout-qualified phase commits.
Phase 3: Review found three defects. An unmapped, unused repository can block a report on a valid qualified commit. Later sessions can contaminate coverage outside the dispatch window. Counting Codex responses requires a script-created thread ID and a matching root exec rollout in the actual dispatch checkout. Fix round 1 covers all three.
Phase 3: The report now requires a checkout only for a named commit or actual review target. Independent re-review passed. Repaired usage attribution uses the checkout passed to Codex and checks the dispatch's time window and thread metadata. All 24 report tests and the receipt success/failure test passed together.
Phase 3: Re-review found missing IDs and conflicting duplicate IDs can overstate measured dispatch coverage. Fix round 2 makes uncertain receipts visible and retains exact-duplicate deduplication.
Phase 3: Independent re-review passed after the repair. All 25 task report tests and the receipt success/failure test passed. The local commit titled "feat: report receipt-linked Codex usage by role" records this increment when its full pre-commit gate passes.
Note: The initial full suite exited 0 with 670 CLI checks and Codex 0.173.0 compatibility. Seven optional downstream migration fixtures were unavailable. Release files were unchanged, so the release checks ran in dry-run mode. Validator repair landed after its suite had finished; the commit gate must check the final tree.
Note: The complete pre-commit suite passed on the repaired tree for 2b7a454.
Note: The usage baseline covers local Codex rollouts linked to scripted dispatch receipts. Synthetic fixtures exercise attribution and the installed CLI compatibility gate checks the Codex installation. An end-to-end live dispatch with measured usage remains unverified.
Note: Outstanding step 1 work includes native dispatch and child-session attribution, Claude response accounting, requested versus observed routing, shared coordinator overhead, doctor output, and a matched translation baseline through required final review.
Note: Steps 2A–2C cover durable provider assignment and independent review, measured compaction and restore size, deterministic waits, handoff receipts, per-task holds, and concurrent budget reservations.
Note: The companion supervisor plan covers admission and decision contracts, isolated Codex transport, profile and queue enforcement, recovery, and a separately authorized hub pilot.
Note: Step 3 requires matched translation and accessibility runs before any savings claim or default change.
Decision: Resume on master at d27aeee. Release v1.24.0 contains both historical phase commits from task/maintenance-token-usage. The original run base remains 825f1d1.
Phase 4: BASE d27aeee. Measure scripted usage in reports and read-only task diagnostics. Include role routing, input distributions and the two-provider synthetic translation fixture. See phase-4/brief.md for acceptance, files, review and checks.
Phase 4: Both public report and doctor tests, 29 report tests, three percentile tests and two driver receipt tests passed. The translation fixture exercises five completed scripted dispatch receipts and one interrupted reservation. Separate synthetic records cover Claude compaction. Shared coordinator overhead, native child ownership, Codex compaction boundaries and matched live provider usage remain open.
Phase 4: Initial review snapshot cd1c6d5d0b2582ad0aac70f8c0bbf023f954ed275cd1b598db64499c845482a7, coverage ca80e47ed51da329b0547069c6c73a88164d17885211d4accca5a441d19406fa. Review and full suite pending.
Note: Native Codex and Claude child attribution need a verified dispatch-to-session link. Missing linkage leaves coverage unknown. The pilot worker cap stays at three.
Note: Requesting coordinator identity has not been independently verified by this worker. Use in-turn waits until a verified marker is available.
Phase 4: Initial specification, quality and security reviews failed. Three repair groups in phase-4/findings-1.md cover task and checkout provenance, terminal and compaction evidence, and unknown final coverage. Reserved wave 1 of 3 with key phase-4-findings-1-cd1c6d5d.
Phase 4: Repair wave 1 finished against findings-1.md. Re-review token 090ad33b6b2aa70ed24470f1102f8756fb7cc5d32f9c653649fdc79e9ed3d255. The prior findings remain open pending independent re-review.
Phase 4: First re-review passed quality and security. Specification review found one remaining provisional-only output claim. Reserved wave 2 of 3 with key phase-4-findings-2-96479c6.
Phase 4: Wave 2 finished. Final specification review passed via task report and doctor. Quality and security passed on wave 1; the terminal-output-only repair kept their reviewed source boundary. Full repository gate runs before the phase commit.
Decision: The owner selected "Keep the pilot at $0 for now". Continue offline template fixtures and checks. Paid benchmarks and downstream adoption remain held.
Phase 4: The serial commit gate exposed a race in the pre-existing lock test. An eight-second scheduling gap reproduced it at d27aeee. Independent quality review passed the test-only repair in review-lock-fixture.md. Keep the six-second production foreground limit and run the complete gate.
Phase 4: Committed 655ab83 on master after the installed full gate passed, including 747 hook, 670 CLI and 33 release fixture checks. Seven optional downstream migration fixtures were unavailable.
Phase 5: Independent review found five native attribution and privacy defects. Wave 1 resolved all five. Wave 2 closed a further privacy finding on header validation before rollout body reads. Reviewed source tree df8be24ca371a468a467ec5d5fc045eba56c9337. See phase-5/re-review-2-security.md.
Phase 5: Integrated seven verified source files onto 655ab83. Review used local synthetic evidence. Shared coordinator attribution outside the enrolled local evidence and matched paid usage remain unverified.
Phase 5: All 46 native, translation and scripted-report tests passed on the integrated checkout. Build validation and the clean-diff check passed. The seven source blobs match the reviewed tree.
Phase 5: The default parallel gate reproduced an unchanged watcher-fixture timing failure. Independent review passed the bounded test-runner change in phase-5/review-test-runner.md. Run all standard pre-commit checks with AT_TEST_JOBS=4.
