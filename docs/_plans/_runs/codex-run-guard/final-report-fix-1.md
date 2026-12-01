Peer: codex (model gpt-6-sol, effort default, cyber daybreak_blue), role implementer, 2026-12-01T11:12:57

## Test plan

| Behaviour | Lowest layer and test |
|---|---|
| Only a positive integer `autoCompactWindow` disables the default budget; a local `null` falls through to project settings | `scripts/tests/test-at.sh`: run-guard context cases |
| An under-budget post-commit check clears `.ctx` without a note; an over-budget commit repeats the note | `plugins/agents-core/hooks/tests/test-hooks.sh`: context cases |

The transcript fixtures used here are one line each.

## Status: DONE

## Summary

Fixed the budget rule and stale `.ctx` handling, then updated the Codex documentation and changelog.

## Files changed

`plugins/agents-core/lib/at.py`, `plugins/agents-core/hooks/context-guard.sh`, both corresponding test scripts, `plugins/agents-core/skills/execute-plan/references/runtime-codex.md`, and `CHANGELOG.md`.

## Checks

- Hook tests: 448 passed, 0 failed.
- `test-at.sh`: 593 passed, 0 failed.
- `git diff --check`: passed.

## Deviations

None. Changes are uncommitted; pre-existing out-of-scope files were left untouched.
