## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:0 I:1 M:2)
1. [I] scripts/tests/test_sup_land.py:27 — this env scrub still lacks `CODEX_SESSION_ID`. Plan fix 4 asks for every scrub list, and the brief wants the suite to pass inside a Codex session. With `CODEX_SESSION_ID=codex-x`, `python3 -m unittest test_sup_land` fails 4 times ("3 != 0 : sup: refused: --allow-claude-files is for the owner's shell, not an agent session"). Without it, the suite passes. So `run-all.sh` fails when run inside Codex, which includes the Codex peer. Cause: the brief's fence left the file out. Fix: one line, after the fence is widened.
2. [M] plugins/agents-core/lib/at.py:1516 — `--session` sets `source = ""`. So in Codex, `arm --watch --session $CODEX_SESSION_ID x` skips the refusal and starts a Claude watchdog on a Codex id. Keeping the env's `source` when the given id equals `session_id()` would close it.
3. [M] plugins/agents-core/lib/lease.py:35-39 — `session_id()` reaches the variable through `session_source()`. It could be `os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CODEX_SESSION_ID") or ""`, with the same result (shrink).
## Evidence
- Helper: Claude id first, then Codex, else "" (empty values fall through). Used at lease.py:85 and :168, sup.py:295 (lazy import) and at.py:1509 (lazy import). The exit-3 message names both variables, and test-at.sh asserts it. `--session` still overrides.
- `--watch` refusal (at.py:1574): runs after `parse_caps` and before `open_record`, `mkdir` and the marker write. A Codex `--watch` therefore writes nothing. The test checks exit 2, the one-line message and no `codex-watch*` files.
- Env strip (task_run.py:217): a codex child drops `CLAUDE_CODE_SESSION_ID` and `CLAUDECODE`; a claude child drops `CODEX_SESSION_ID` and `CODEX_THREAD_ID`. Both directions are right.
  - peer.py:332/403 go through `Harness`, so peers are covered.
  - A peer cannot use the stripped `CLAUDECODE` to start a nested peer: `AT_PEER_DEPTH` blocks that already.
  - An inherited `CLAUDE_PID` stays in a codex child. This is harmless, because the Codex session id decides lease ownership first.
- test-hooks.sh `assert_eq`: it really was missing. Since 6ef7446, line 232 printed "command not found" and the suite went on, because there is no `set -e`. The patch-id check never counted. It now runs and PASSes. No other definition exists in that file and it sources no helper, so nothing is shadowed.
- `unset AT_PEER_DEPTH`: correct. The drift case at :1375 sets the variable itself, and an inherited value would mute the other drift cases.
- Codex Stop payload test: has all 9 keys including `turn_id`; blocks with exit 2 and passes `Run: BLOCKED x`. The hook did not change, so this is a regression guard.
- Acceptance:
  - Codex arm, status and disarm all work.
  - `--watch` gives exit 2 and writes no marker.
  - `sup land --allow-claude-files` is refused in Codex.
  - A peer does not inherit the parent's session id.
  - The live check belongs to the orchestrator and is still pending.
- Suites on a scratch clone with the diff applied: test-at 583/0, test-hooks 437/0, test_task_run OK. With Codex env set: test_lease, sup_ask, sup_topics, sup_watch, sup_tick, sup_workers, sup_flow and run_watch all pass.
- Size: +100/-17, code net +27 and test net +56, within the Shape line. No file is flagged.
- Consequences:
  1. Callers: `session_id` is new. The only caller signature that changed is the test helper `run(parent_env=)`.
  2. Helpers relied on: `die(code=2)` prints the `at: ` prefix, and the exact-line assertion matches it.
  3. Newly reachable path: a Codex arm writes `<guard dir>/<codex id>` only; the `--watch` refusal writes nothing.
  4. Same invariant elsewhere: `lease clear` is now refused in Codex (fix 6), with a test. `sup_ask` and `sup_workers` still read only the Claude id; the plan puts the supervisor out of scope.
  5. Failure paths: the exit-3 and exit-2 messages go to stderr only; nothing is persisted.
  6. Each test fails when its fix is reverted:
     - Removing the refusal gives 3 test-at FAILs. That run also started a real watcher in my scratch copy; I killed it.
     - Removing the strip fails test_task_run.
     - The lease `session` assertion fails on revert (`None` vs `codex-s1`).
- Files: /home/vi/work/vitalii/repos/project_template/scripts/tests/test_sup_land.py, /home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/lease.py
Report: docs/_plans/_runs/codex-run-guard/phase-1/review.md