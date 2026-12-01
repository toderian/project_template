# Phase 1 fix round 1

Fix round for phase 1 of docs/_plans/codex-run-guard.md. Your earlier report: phase-1/report.md. The
reviews: phase-1/review.md (FAIL) and phase-1/review-security.md (PASS). The phase 1 work is in the
working tree, uncommitted. Change only what the findings below need. Do not start `codex exec`,
`claude -p` or `at peer run`, and do not commit.

1. [I] Test env-scrub lists still lack `CODEX_SESSION_ID` (with `CODEX_SESSION_ID=codex-x` set,
   `python3 -m unittest scripts/tests/test_sup_land.py` fails 4 times). Add it, and `CODEX_THREAD_ID` where
   Claude vars are scrubbed, in `scripts/tests/test_sup_land.py:27`, `test_sup_flow.py`, `test_run_watch.py`,
   `test_sup_workers.py` and `scripts/tests/live/lib.sh`. Then run each touched unittest with
   `CODEX_SESSION_ID=codex-x CODEX_THREAD_ID=codex-x` set, to prove it.
2. [M] `at.py` ~1516: `--session` sets `source = ""`, so in Codex `arm --watch --session <id>` skips the
   refusal and starts a Claude watchdog. Fix: refuse `--watch` whenever the environment's session source is
   codex (computed before the `--session` override), whatever `--session` says. Add a test-at.sh case.
3. [M] `lease.py`: `session_id()` can be `CLAUDE_CODE_SESSION_ID or CODEX_SESSION_ID or ""` directly. Keep
   `session_source()` for the `--watch` check. Shrink.
4. [M] Owner-only refusals rest on an undocumented Codex variable. In `lease.clear` and `sup.cmd_land`
   (`--allow-claude-files`), also refuse when `AT_TASK_ROLE` is set (`task_run.Harness` always sets it for
   a peer or driver child). Add one test each.
5. [M] `task_run.Harness` strips only `CLAUDE_CODE_SESSION_ID` and `CLAUDECODE` for a codex child. Use
   `run_watch.SESSION_ENV` (it already lists `CLAUDE_PID`, `CLAUDE_CODE_CHILD_SESSION`, the messaging socket
   and token, and the rest) for a codex child. Keep `CODEX_SESSION_ID` and `CODEX_THREAD_ID` for a claude
   child. Do not strip anything a claude child needs. Extend the existing env test.

Scope fence: the phase 1 files plus `scripts/tests/test_sup_land.py`, `test_sup_flow.py`,
`test_run_watch.py`, `test_sup_workers.py` and `scripts/tests/live/lib.sh`.
Checks: the touched unittests (with and without the Codex vars), plus test-at.sh and test-hooks.sh if
each finishes in under ~5 minutes. Report in the implementer shape (`## Test plan` first, `## Status:`).
