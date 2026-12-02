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
current_phase: 1
updated: 2026-12-02T16:40:08Z
---
# Run ledger — maintenance-token-usage

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | reviewing | 2 | PASS | PASS | — | 0 | — | — |
| 2 | reviewing | 1 | PASS | PASS | — | 0 | — | — |
| 3 | pending | 0 | — | — | — | 0 | — | — |

Phase 1: BASE 825f1d1. Verify guard help and invalid flags preserve the watcher, qualified phase commits resolve in their named checkout, and Codex response usage supplies the latest valid context sample.
Phase 1: New regression tests against 825f1d1 reproduced destructive disarm help, a successful exit on a typo, and unknown context for a response with 32 input tokens. After integration, all 47 run-watch tests and all 24 supervisor digest tests passed.
Phase 1: Independent review found two validator defects. A checkout at an older base can omit a recorded qualified tip from final policy inputs. A slug resolving to the primary checkout can count the same repository twice when the run uses a linked worktree. Fix round 1 covers both.
Phase 1: Fix round 1 validates recorded phase history against the current checkout and resolves linked worktrees to the actual run checkout. All four QualifiedRunState regressions passed, including stale history and linked-checkout final inputs. Independent re-review passed.
Phase 2: Apply maintenance decision guidance to supervisor chat and ticks. Exercise compatible choices, evidence collection, and owner-reserved outcomes with disposable fixtures.
Phase 2: The fixture delivers shared guidance to chat and elevated questions, then exercises the queue, grants, and answers with scripted choices. It does not exercise a live Codex supervisor transport.
Phase 2: Independent review passed for the shared guidance and scripted decision routes.
Phase 3: Extend the task report's usage baseline and verify the report can read checkout-qualified phase commits.
Note: The initial full suite exited 0 with 670 CLI checks and Codex 0.173.0 compatibility. Seven optional downstream migration fixtures were unavailable. Release files were unchanged, so the release checks ran in dry-run mode. Validator repair landed after its suite had finished; the commit gate must check the final tree.
Note: Outstanding step 1 work includes per-role provider routing evidence, token and cost coverage, shared overhead, failures, retries, and native/scripted dispatch attribution.
Note: Steps 2A–2C cover durable provider assignment and independent review, measured compaction and restore size, deterministic waits, handoff receipts, per-task holds, and concurrent budget reservations.
Note: The companion supervisor plan covers admission and decision contracts, isolated Codex transport, profile and queue enforcement, recovery, and a separately authorized hub pilot.
Note: Step 3 requires matched translation and accessibility runs before any savings claim or default change.
