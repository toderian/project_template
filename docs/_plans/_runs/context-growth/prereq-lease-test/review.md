Status: DONE
Verdict: FAIL
[Important] (diff) scripts/tests/test_lease.py:271 — The wrapped loop never expires, and `self.at` has no timeout. If `run()` regressed to hold the table lock while the command runs, `states()` at line 275 would block in `locked()`. `release` would never be created, and `p.wait(timeout=30)` would never be reached, so the suite hangs. The old `sleep 1.5` ended by itself and failed the case. — Cap the loop so the command self-expires, e.g. `i=0; while [ ! -e "$1" ] && [ -d "${1%/*}" ] && [ $i -lt 1200 ]; do sleep 0.05; i=$((i+1)); done` (at least 60 s, longer than the 30 s poll).
[Minor] (pre-existing) scripts/tests/test_lease.py:117 — Other cases still use short fixed or bounded waits (also about lines 375, 428, 437, 494, 523, as the implementer's report lists). — Out of scope; follow-up.
Report: docs/_plans/_runs/context-growth/prereq-lease-test/review.md

Evidence:
- Held while running: line 279 `== "held"`. Second taker refused: line 280 `returncode == 3`. Free afterwards: line 284 `is None`. All three are unchanged in the patch, which touches only this test file.
- No fixed sleep decides an assertion: the command lives until `release.touch()`, and the poll stops at 30 s or when `at lease run` exits.
- Cleanup: `release.touch()`, `kill`, `wait` runs before `tmp.cleanup` (LIFO). The `sh` child then exits on the file or the missing directory, so no process or file is left. Python stdlib only.
- Hang path: `plugins/agents-core/lib/lease.py:163-168` blocks with `wait=None`, and both `take` (line 354) and `list_all` (line 641) use it. This comes from reading the code; I did not run the mutation or any test.