## Follow-ups

1. Submodule checkouts: `coordinator-tools.sh:48-60` also compares `rev-parse --show-toplevel`.
2. "Cannot tell": the same function returns 2 when `git worktree list` fails; the memory and task-output callers refuse it. A payload with no `cwd` still counts as outside, keeping an existing task-output test. A non-git session directory is now refused both.

Both tested in `test-hooks.sh`, before the planted-module test.

3. No code change. Both CLIs exit 1 with a configuration error (``legacy `profile = "wide"` config is no longer supported``):
   - installed 0.178.0
   - `@openai/codex@0.147.0`

| Command | Exit |
|---|---|
| `test-hooks.sh` (1446 passed) | 0 |
| `test_codex_compat.py` | 0 |
| `test_task_run.py` (88 passed) | 0 |
| `build.py --check` | 0 |

Nothing committed.

## Status: DONE
## Summary: Two follow-ups fixed; the third needs no change.
## Files changed: `<p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh`, `<p2 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`
## Not checked: no live Codex run
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-2/report.md
