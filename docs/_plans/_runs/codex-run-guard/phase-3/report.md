Peer: codex (model gpt-6-sol, effort default, cyber daybreak_blue), role implementer, 2026-12-01T11:01:06

## Test plan

| Behavior | Lowest-layer check | Result |
|---|---|---|
| `autoCompactWindow` disables the default budget; an explicit budget wins | `test-at.sh` run-guard context cases | Passed |
| A brief rechecks context, refreshes or clears `.ctx`, and refuses when the recheck is unavailable | `test-hooks.sh` context-guard cases | Passed |
| The note offers `/compact` | `test-hooks.sh` note assertions | Passed |

No fixture files were added. `test-at.sh`: **591 passed, 0 failed**. `test-hooks.sh`: **445 passed, 0 failed**. Bash and Python syntax checks and `git diff --check` passed.

## Status: DONE
## Summary: The run guard now defers to repo autocompaction unless a context budget is explicit, and a brief can proceed after compaction without re-arming.
## Files changed: `at.py`, `context-guard.sh`, both test suites, `execute-plan/SKILL.md`, `run-state.md`, `runtime-codex.md`, `README.md`, `CHANGELOG.md`.
## Not checked: `run-all.sh`; the orchestrator owns that check. No files were staged or committed.
