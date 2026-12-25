Status: DONE
Verdict: PASS
Report: docs/_plans/_runs/context-growth/prereq-run-watch-test/review.md
[Minor] (diff) scripts/tests/test_run_watch.py:71 — `tearDown` runs `self.reset()` before it kills `self.procs`. If `disarm` exceeds its 10 s limit, `tearDown` raises and the fake session, now 300 s instead of 30 s, stays alive. It inherits the test's output streams, so a piped run could also wait for it. The normal pass and fail paths do clean up. — In `live()`, register `self.addCleanup(p.wait, timeout=30)` and then `self.addCleanup(p.kill)` (cleanups run last-in first-out).
[Minor] (pre-existing) scripts/tests/test_run_watch.py:118 — `p.wait()` after `terminate()` has no limit here and at line 336, and some `subprocess.run` calls (for example lines 153 and 421) have none either, so a broken product can hang the suite. — Add `timeout=30` in a separate change.
[Minor] (pre-existing) scripts/tests/test_run_watch.py:640 — a live session that is not parked also gets the idle notice with `--idle 0`, so this case would still pass if parking broke. — Also assert that `waiting on supervisor` is in `sup_log()`.
Evidence:
Spec: the diff touches only this test file and deletes or changes no assertion; the changes are the deadlines, the clock, the fake session's lifetime and the `tearDown` limits.
Both repaired cases still require their positive result (lines 632 and 640); `wait_for` returns `pred()` at the deadline, so a missing notice or `dead` event still fails.
No "no notice" check got shorter: those use fixed sleeps or a finished watcher run, and the longer default only extends waiting.
Each `live()` process is added to `self.procs` before anything can fail (line 99). Line numbers above are from the current file; no tests were run in this read-only review.