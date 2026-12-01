## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)

## Evidence
- **F1 fixed.** The scrub lists now include `CODEX_SESSION_ID` and `CODEX_THREAD_ID` in `test_sup_land.py:27`, `test_sup_flow.py:88`, `test_run_watch.py:64-65`, `test_sup_workers.py:107` and `live/lib.sh:25`. `test_sup_land` and `test_sup_flow` also scrub `AT_TASK_ROLE`.
- **F1 test runs.** With `CODEX_SESSION_ID=codex-x CODEX_THREAD_ID=codex-x` set: sup_land 72 OK, sup_flow 5 OK, run_watch 44 OK, sup_workers 63 OK, lease 17 OK, task_run 65 OK. Without the vars: sup_land, task_run and lease together ran 154 OK. With `AT_TASK_ROLE=implementer` plus `CODEX_SESSION_ID` set, test_lease ran 17 OK.
- **F2 fixed.** At `at.py:1510`, `source` is computed before the `--session` override, and the `source = ""` line is gone. The `--watch` refusal at `at.py:1574` therefore holds whatever `--session` says. New test-at.sh case: `CODEX_SESSION_ID=... arm --watch --session codex-watch-explicit` must exit 2, print one refusal line and write no marker or side file.
- **F2 on a Claude session that inherited `CODEX_SESSION_ID`.** No regression. `session_source()` (`lease.py:27`) checks `CLAUDE_CODE_SESSION_ID` first, so such a session reports `claude` and `--watch` still works. The refusal fires only when no Claude ID is present. In that case the session ID really is the Codex one, and a Claude watchdog resuming it would be wrong.
- **F3 fixed.** `session_id()` is now one line, Claude first (`lease.py:35`), and `session_source()` stays for the `--watch` check.
- **F4 fixed.** `lease.clear` (`lease.py:165`) and `sup` land with `--allow-claude-files` (`sup.py:296`) now also refuse when `AT_TASK_ROLE` is set. One new test each: `test_lease.py` `test_child_role_cannot_clear_without_session_id`, and a test-at.sh `sup land` case expecting exit 3.
- **F4 effect on owner paths.** Only `task_run.py:216` sets `AT_TASK_ROLE` (grep of plugins). An owner shell never has it, and the supervise skill already lists `lease clear` as owner's shell only.
- **F4 effect on existing tests.** I checked every suite that runs `lease clear` or `--allow-claude-files`. Each one scrubs `AT_TASK_ROLE` or only string-matches the command (`test_sup_guard.py`, `test_sup_tick.py`).
- **F5 fixed.** A Codex child now has all of `run_watch.SESSION_ENV` removed (`task_run.py:217-223`). A Claude child loses only the two Codex vars.
- **F5 strip removes nothing a Codex child needs.** Every `SESSION_ENV` entry is `CLAUDE*` session or IPC metadata: socket/token, `CLAUDE_PID`, `CLAUDE_CODE_EXECPATH`, `CLAUDE_EFFORT`, entrypoint. `PATH`, `HOME` and the `AGENTS_*` vars are kept, and Codex reads none of the removed ones.
- **F5 test.** It now plants all 11 vars in the parent env. It asserts none reach a Codex child and all reach a Claude child, and the fake harness logs every `CLAUDE_`/`CODEX_` key.
- **Not run:** test-at.sh, test-hooks.sh and run-all.sh. The implementer reports 588 CLI and 437 hook assertions passing.

Consequences:
1. `session_id()` return values are unchanged for every caller: Claude first, then Codex, then "". Callers: at run-guard, lease, sup land.
2. The run-guard check depends on `session_source()`; its fallthrough "" means no session, which already exits 3 before the check.
3. The new refusal paths write nothing: `die` comes before any marker write (test asserts 0 files). `lease clear` and `sup` refuse before taking a lock or touching git.
4. An `at task run` child gets `AT_TASK_ROLE` whatever harness it runs. A child with neither the role nor a session ID cannot exist under `task_run`.
5. Failure paths print stderr only and persist nothing.
6. Inputs that make each new check fail: `--session X` with `CODEX_SESSION_ID` set (F2); `AT_TASK_ROLE` with no session ID (F4); `CLAUDE_CODE_MESSAGING_TOKEN` reaching a Codex child (F5).

Report: docs/_plans/_runs/codex-run-guard/phase-1/re-review-1.md