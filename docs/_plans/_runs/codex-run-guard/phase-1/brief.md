# Phase 1 brief: arm and hold the turn in Codex

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI), checkout
/home/vi/work/vitalii/repos/project_template, branch master. Plan: docs/_plans/codex-run-guard.md.
Read "Why + scope", "Existing solutions", "### Phase 1" and "Critique history" in full: they are the
spec. Phase 2 is context only. The live facts in the plan were already probed; do not re-probe them,
and do not start `codex exec`, `claude -p` or `at peer run` yourself.

## This phase

Checklist:
- [ ] `session_id()` in `plugins/agents-core/lib/lease.py`: `CLAUDE_CODE_SESSION_ID`, else
      `CODEX_SESSION_ID`, else "". Also a way for callers to know which harness supplied it (for the
      `--watch` refusal), e.g. `session_source() -> "claude" | "codex" | ""` or a tuple; keep it ≤ 15 lines.
- [ ] Use it in `lease.py:70` and `lease.py:153`, `plugins/agents-core/lib/sup.py:295` (lazy import), and
      `plugins/agents-core/lib/at.py` `cmd_run_guard` (~1509, lazy import). The exit-3 message (~1522) names
      both variables. `--session ID` keeps overriding.
- [ ] `at run-guard arm --watch` when the id came from `CODEX_SESSION_ID`: exit 2, one stderr line
      ("the watchdog restarts only Claude sessions; arm without --watch"), no marker or side file written.
- [ ] `plugins/agents-core/lib/task_run.py` `Harness` `run_env` (~216): strip the other harness's session
      variables. For a codex child: `CLAUDE_CODE_SESSION_ID`, `CLAUDECODE`. For a claude child:
      `CODEX_SESSION_ID`, `CODEX_THREAD_ID`. So a peer never arms or leases under its parent's id.
- [ ] Tests:
      - `scripts/tests/test-at.sh`: arm, status and disarm with only `CODEX_SESSION_ID` set;
        `--watch` refused in Codex (exit 2, no marker); exit-3 message with neither set.
      - `plugins/agents-core/hooks/tests/test-hooks.sh`: `run-guard.sh` with a Codex-shaped Stop payload
        (keys cwd, hook_event_name "Stop", last_assistant_message, model, permission_mode, session_id,
        stop_hook_active, transcript_path, turn_id) blocks a reply with no `Run:` line (exit 2) and
        lets `Run: BLOCKED x` through.
      - `scripts/tests/test_lease.py`: the lease records the Codex session when only `CODEX_SESSION_ID` is set.
      - `scripts/tests/test_task_run.py` or `test-at.sh` (peer): a codex child's env lacks
        `CLAUDE_CODE_SESSION_ID` and `CLAUDECODE` (the fake harness/peer can record env).
      - Add `CODEX_SESSION_ID` (and `CODEX_THREAD_ID` where Claude vars are scrubbed) to every test
        env-scrub list: `test_lease.py:14`, `test_sup_ask.py:24`, `test_sup_topics.py:60`,
        `test_sup_watch.py:49`, `test_sup_tick.py:54`, and the env cleanup in `test-at.sh`, so the suite
        passes when run inside a Codex session.

Acceptance:
- In a Codex session, `at run-guard arm` exits 0 and `status` shows the targets.
- `arm --watch` in Codex exits 2 and writes no marker.
- `at sup … --allow-claude-files` is refused inside a Codex session.
- A peer started by `task_run.Harness` does not inherit the other harness's session id.

## Scope fence

May edit: plugins/agents-core/lib/lease.py, lib/at.py, lib/sup.py, lib/task_run.py,
scripts/tests/test-at.sh, scripts/tests/test_lease.py, scripts/tests/test_task_run.py,
scripts/tests/test_sup_ask.py, test_sup_topics.py, test_sup_watch.py, test_sup_tick.py,
scripts/tests/fixtures/fake-harness.py, scripts/tests/fixtures/fake-peer.py,
plugins/agents-core/hooks/tests/test-hooks.sh. Nothing else. Do not commit, push, switch branches or stash.

## Checks you run

Only the tests of files you touched, each under two minutes: `python3 -m unittest` on the touched
`test_*.py`; for `test-at.sh` and `test-hooks.sh`, run them if they finish in time, else name them in
your report. The orchestrator runs `run-all.sh` and the live check.

## Report

Implementer report shape: `## Test plan` first (commands and results), then `## Status: DONE |
DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, `## Summary`, files changed, deviations.
