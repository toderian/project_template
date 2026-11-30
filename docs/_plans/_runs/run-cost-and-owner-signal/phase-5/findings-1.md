# Phase 5 findings, round 1

Source: review.md (FAIL).

1. [I] The wait loop retries on any nonzero exit; `at lease run` passes the command exit code through, so a failing job reruns forever. Retry only on exit 3.
2. [I] Step 1 item 2 "up to that resource's limit" is missing.
3. [M] report.md line count says +5; diff is +6/-1.
