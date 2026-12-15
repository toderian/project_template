Status: DONE. Both counts in `scripts/tests/test-codex-live.sh` now match the generated `hooks.codex.json`.

- Line 100: `(.hooks.PreToolUse | length) == 3 and` is now `== 2 and`.
- Line 107: `([.hooks[][]?.hooks[]?.command] | length) == 17` is now `== 16`.

Tests:
- `python3 scripts/build.py --check` printed `build: ok`.
- `bash scripts/tests/test-codex-live.sh` printed `test-codex-live: ok (Codex 0.173.0, 77 skills, 10 policies, 7 roles)`.

Nothing else in that file changed. Nothing is staged or committed.

Saved: docs/_plans/_runs/template-run-friction/phase-3/fix-1.md

## Status: DONE
## Summary: test-codex-live.sh counts updated to 2 groups and 16 commands
## Files changed: scripts/tests/test-codex-live.sh
## Not checked: run-all.sh (worker runs it)