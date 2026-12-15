## Test plan
| Behaviour | Layer | Test |
|---|---|---|
| arm prints "peer checks: not enabled" | test-at.sh | "arm says when no peer is configured" |
| arm prints the unavailable-peer line | test-at.sh | "arm names a configured peer that is unavailable" |

Result: bash scripts/tests/test-at.sh: 857 passed, 0 failed.
at.py +5, test-at.sh +6 (path is plugins/agents-core/lib/at.py; scripts/tests/test-at.sh is at repo root, not under agents-core as the plan table says).
No generated files.

## Status: DONE
## Summary: run-guard arm prints one peer line
## Files changed: plugins/agents-core/lib/at.py, scripts/tests/test-at.sh
## Not checked: run-all.sh (worker runs it)
