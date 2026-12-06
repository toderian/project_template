## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)

1. non-blocking: `plugins/agents-core/hooks/tests/test-hooks.sh:1425`. The plan says "lets Bash and Write through", but the new test only runs `cl_tool Bash`. Write goes through the same gate path, so the risk is low.
2. non-blocking: `plugins/agents-core/hooks/tests/test-hooks.sh:1427`. The "stale receipt stays fenced" test covers a plan edited after the receipt. The plan's other fence cases are "no receipt" and "state file edited after it". A state file edited after the receipt is covered at line 1431, but only through the Stop guard, not the tool gate. The older "checkout writes" case covers the no-receipt fence.

Evidence:
- **Code step:** `coordinator-tools.sh:18-23` runs after the DONE check. It requires a well-formed marker with no `task` lines. It loops over `state` lines through `lib/plan_receipt.py` and exits 0 only when all pass. An empty list leaves it fenced. The task path is untouched.
- **Shape:** +6 lines in `coordinator-tools.sh`, which meets the "at most +6" limit. +2 test lines, matching "two tests". `size.md` agrees with the diff.
- **Tests:** both exist and run as `run_case` with expected exit 0 and 2. The report records 1218 passed, 0 failed.
- **Wave check:** the `run-all` failure is in `test-codex-live.sh`, which belongs to P3. I ignored it as instructed.
- **Growth:** none beyond the plan.

Report: docs/_plans/_runs/template-run-friction/phase-2/review.md