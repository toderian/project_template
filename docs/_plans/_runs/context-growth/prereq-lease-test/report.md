# Lease test under load

## Test plan

| Behaviour | Layer | Test |
|---|---|---|
| A wrapped run holds the lease only while its command runs; a second taker is refused meanwhile | CLI test | `test_wrapped_run_holds_the_lease_only_while_the_command_runs` (`scripts/tests/test_lease.py`) |

No new test and no fixture.

## Cause

Test timing, not a product race.

- `scripts/tests/test_lease.py:269` (before the change) wrapped `sleep 1.5`, a command that ends by itself.
  The poll at lines 271-274 and the two checks at lines 275-276 each start an `at lease` process.
  Under load these take longer than the command lives.
  - The command ends and the lease is released before a poll sees it: `None != 'held'`.
  - A poll sees `held`, then the command ends before `take` runs, so `take` succeeds: `0 != 3`.
- `plugins/agents-core/lib/lease.py`, `run()`: `take()` writes the record under the table lock before the
  command starts, and `release()` runs only after `wait()` on the command returns. No window found where the
  command runs without the lease.

## Change

One case. The wrapped command now lives until the test creates a `release` file (it also ends if the
temporary directory is gone). The poll has a 30 s deadline and stops early if `at lease run` exits.
`p.wait` has a 30 s timeout. All three assertions are unchanged. The loop was inline, so there is no shared
helper and no other case changed.

## Checks

The case and the file were run as `run-all.sh` runs the file: `python3 scripts/tests/test_lease.py`.

| Check | Result |
|---|---|
| Before the change, the case under `nice -n 19` (load 31.20 to 47.39) | 13 of 15 failed, with both failure texts |
| After: the case, 20 times | 20/20 passed |
| After: the case under `nice -n 19`, 10 times | 10/10 passed |
| After: the whole file (65 tests), 5 times | 5/5 passed |

1-minute load for the three checks after the change: 46.87 at the start, 42.65 at the end.
`scripts/tests/run-all.sh` was not run.

`git diff --stat -- scripts/tests/test_lease.py`: 1 file changed, 10 insertions, 7 deletions.

## Same pattern, left alone

All in `scripts/tests/test_lease.py`, by line after the change. None failed in the 5 whole-file runs.

- `test_wait_queues_in_order_and_takes_on_release` (lines 117-123): bounded poll of about 100 tries for the queue entry, no assertion on timeout.
- `test_owed_resource_with_a_restore_command_recovers_and_run_leases_never_pass` (lines 375-378): 100 tries of 0.05 s, then reads the record.
- `test_two_runs_of_one_session_exclude_each_other` (lines 428-430): 50 tries of 0.1 s.
- `test_run_releases_on_sigterm` (lines 437-442): 5 s deadline for the poll and for `p.wait`.
- `running` / `gone` helper (lines 494-496): 5 s deadline.
- Service takeover case (line 523): fixed `sleep(0.2)`.
- `test_guard_fails_open_when_the_lease_table_lock_stays_taken` (line 265): asserts an elapsed time under 5 s.

## Fix round 1

Changed (`scripts/tests/test_lease.py` only):

- The wrapped command's loop stops after 1200 polls of 0.05 s (60 s or more) and exits non-zero when the
  `release` file is still missing.
- The `at` helper has a default timeout of 120 s; a caller can pass its own. A stuck call now fails the case.
- Cleanup is unchanged: it runs on every path, creates `release`, kills `at lease run` and waits for it.
- Minor finding (short waits in other cases): not a one-line change, left as is.

| Check | Result |
|---|---|
| The wrapped command alone, `release` never created | ended by itself, exit 1, after 107 s on a loaded machine |
| The case, 10 times | 10/10 passed |
| The case under `nice -n 19`, 5 times | 5/5 passed |
| The whole file (65 tests), 3 times | 3/3 passed |

1-minute load for the three case and file checks: 82.52 at the start, 30.90 at the end.
`scripts/tests/run-all.sh` was not run. The product fault the review describes (table lock held during the run)
was not injected.

`git diff --stat -- scripts/tests/test_lease.py`: 1 file changed, 13 insertions, 8 deletions for the whole change.
