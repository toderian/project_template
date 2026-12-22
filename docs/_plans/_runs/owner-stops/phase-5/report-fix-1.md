## Fix round 1

All 9 items are fixed in `<p5 lane>`, uncommitted. Paths below are under `plugins/agents-core/lib/`.

1. **Spent auto gate with no verdict:** fixed. `peer cap` accepts the row and prints the previous gate's open criticals (`peer.py:1026`). A failed dispatch prints no retry or park advice and points to `peer cap` (`peer.py:543`). The next `peer run` writes the note line.
2. **Concurrent runs:** fixed with one store-wide lock from the count to the record (`peer.py:349`).
3. **Base moved backwards:** fixed. The recorded base must be an ancestor of the new one (`peer.py:370`).
4. **Unbounded verdictless replies:** fixed. A gate row forgives two, then counts (`peer.py:398`). A reply with parsed findings is always saved (`peer.py:908`).
5. **Lower `--max-rounds`:** fixed. It is final (`task_objective.py:97`, `:125`; `task_run.py:1602`).
6. **Unreadable grant record:** fixed, reads `strict` (`grants.py:468-474`).
7. **Driver stops at the old cap:** fixed at `task_run.py:1395` and `:1444`, `task_phase.py:244`, `task_run_final.py:430` and `:464`.
8. **Base stricter than HEAD:** test added. It fails when the base revision is dropped from `_auto_limit`.
9. **`peer-failure.json`:** removed. `credits` and `policy` send their notice once, even after an earlier park notice (`peer.py:490-520`).

**Tests added:**
- `test_review_policy.py`:
  - `test_a_timed_out_auto_dispatch_leaves_the_follow_up_stamp`
  - `test_a_failed_login_on_the_auto_dispatch_leaves_the_follow_up_stamp`
  - `test_two_rows_of_one_task_open_one_auto_gate_between_them`
  - `test_a_base_that_moved_backwards_opens_no_gate`
  - `test_a_base_policy_of_zero_wins_over_a_head_that_allows_a_gate`
  - `test_the_third_reply_without_a_verdict_counts`
  - `test_a_short_reply_with_findings_is_saved_even_when_it_mentions_a_failure_word`
  - `test_an_unreadable_grant_record_reads_strict`
  - `test_an_already_notified_park_still_sends_a_credits_notice_once`
- `test_task_run.py`: `test_one_run_repairs_past_the_cap_while_the_count_falls_but_never_past_a_lower_max_rounds`

**Changed tests:**
- The third verdictless reply now counts, so the old "not counted" assertion is gone.
- The `peer-failure.json` assertions are removed with the file, including one in `test-at.sh`.
- The ceiling test also covers a caller limit below the policy cap.

| Command | Result | Exit |
|---|---|---|
| `python3 scripts/tests/test_review_policy.py` | 47 tests OK | 0 |
| `python3 scripts/tests/test_task_run.py` | 89 tests OK | 0 |
| `bash scripts/tests/test-at.sh` | 842 passed, 0 failed | 0 |
| `python3 scripts/build.py --check` | build: ok | 0 |
| `git diff --check` | clean | 0 |

| File | Net lines, this round | Net lines, total |
|---|---|---|
| `peer.py` | +33 | +202 |
| `grants.py` | +4 | +4 |
| `task_objective.py` | +3 | +13 |
| `task_run.py` | +2 | +2 |
| `task_run_final.py` | +2 | +2 |
| `task_phase.py` | +1 | +1 |
| `review_policy.py` | 0 | +3 |
| `test_review_policy.py` | +137 | +347 |
| `test_task_run.py` | +16 | +16 |
| `test-at.sh` | -1 | +9 |

## Status: DONE_WITH_CONCERNS
## Summary: All 9 review findings fixed; scoped tests pass.
## Concerns:
- **Item 5 goes past "re-read only".** `note_review` in `task_run.py` now also passes the policy cap; without it the objective cannot tell that the caller lowered the limit.
- **`peer cap` can run early.** It accepts an auto-gate row while that dispatch is still in flight, because `cap` takes no lock.
- **Classified replies use the allowance.** A short `credits` or `login` reply is one of the two forgiven replies.
- **Hook false positive, for P1.** `block-dangerous-git.sh` in the live plugin refused a `grep` of `grants.py` that shared a command line with `python3`.
## Files changed: the ten files in the line table
## Not checked: `run-all.sh` and real peer CLIs (both forbidden). The driver test covers the phase loop only, so the re-reads in `task_phase.py` and `task_run_final.py` have no test of their own.
