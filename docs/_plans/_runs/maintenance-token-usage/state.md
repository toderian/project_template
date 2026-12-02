---
task: maintenance-token-usage
task_file: docs/_plans/maintenance-token-usage.md
runtime: codex
mode: small
mode_reason: Initial local increment covers three independent corrections to existing paths.
base_rev: 825f1d120081a3651afd208701a11a5479068f7a
branch: task/maintenance-token-usage
work_mode: task-branch
autonomy: L1
current_phase: 3
updated: 2026-12-02T16:53:10Z
---
# Run ledger — maintenance-token-usage

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 2 | PASS | PASS | — | 0 | 2b7a454 | — |
| 2 | committed | 1 | PASS | PASS | — | 0 | 2b7a454 | — |
| 3 | reviewing | 3 | PASS | PASS | — | 0 | — | — |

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
