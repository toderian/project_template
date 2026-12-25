# Run watch tests under load

## Test plan

| Behaviour | Layer | Test (`scripts/tests/test_run_watch.py`) |
|---|---|---|
| A parked session with a live process gets the idle notice and is not restarted | CLI test | `test_a_parked_session_with_a_live_process_gets_the_idle_notice` |
| A parked session that died gets one `dead` event and is not restarted | CLI test | `test_a_parked_session_that_died_gets_one_dead_event_and_a_live_one_the_idle_notice` |

No new test and no fixture.

## Cause

Both cases: (a), the test gave the watcher 5 s. No race in the product code explains the failures.

- Idle notice (line 640 before the change, `wait_for(..., 5)`): the watcher must start, tick, and run
  `at notify` as a child (`plugins/agents-core/lib/run_watch.py`, `send()` calls `at()`, limit 120 s).
  The failed runs' watcher log shows `waiting on supervisor` and no `notify idle` line yet: the notice was
  still being sent when the test gave up.
- Dead event (line 631 before the change, `wait_for(..., 5)`): the watcher must start and run
  `sup_event.py` as a child (`run_watch.py`, `sup_event()`). The failure prints no log.

## Change

- `wait_for` default deadline 10 s to 30 s, on the monotonic clock. A passing wait returns at once.
- The three explicit 5 s deadlines (restart after the park ends, dead event, idle notice) use the default.
- The fake live session sleeps 300 s in place of 30 s, so it outlives the waits; `tearDown` kills it.
- `tearDown`: `p.wait` and `pgrep` have a 30 s limit.
- All assertions are unchanged.

`git diff --stat -- scripts/tests/test_run_watch.py`: 1 file changed, 10 insertions, 9 deletions.

## Checks

| Check | Result |
|---|---|
| Before: each case 15 times under `nice -n 19` (load 39.58 to 33.08) | 0 of 15 failed, both cases; not reproduced this way |
| Before: both cases with a 6 s delay added to the notify command and to `sup_event.py` | both failed, with the failure texts of the suite runs |
| After: the same forced delay | both passed |
| After: each case 20 times | 20/20 and 20/20 |
| After: each case 10 times under `nice -n 19` | 10/10 and 10/10 |
| After: the whole file (47 tests) 5 times | 5/5 passed |

The delay was injected from outside the repository; no product or test file held it.
1-minute load for the last three checks: 28.97 at the start, 24.25 at the end. This is lower than in some of
the failed suite runs. `scripts/tests/run-all.sh` was not run.

## Product limit found, not changed

`run_watch.py` `sup_event()` kills `sup_event.py` after 8 s and ignores the error, and `tick()` sets
`said_dead` before the call. An event writer slower than 8 s therefore loses the `dead` event for good.
Nothing shows that this happened in the failed runs: the test stopped waiting after 5 s. If it happens with
the new 30 s deadline, the case still fails.

## Same pattern, left alone

Line numbers after the change, all in `scripts/tests/test_run_watch.py`.

- `watch()` and `sup_watch(wait=True)`: 20 s limit on the watcher run (lines 111, 601; also line 160).
- `disarm` and `arm` calls: 10 s limit (lines 86, 342-355, 381, 401, 595).
- Racing arm calls: `communicate(timeout=10)` (line 363).
- Elapsed-time assertion: under 5 s (line 171).
- Fixed sleeps before a check (lines 118, 229, 336, 366, 402, 619-620, 633). Those at 402 and 633 check that
  nothing happens, so load cannot fail them.
- `FAKE` resumed session and `test_is_watcher_needs_watch_session_id_adjacent` processes: fixed lifetimes.
