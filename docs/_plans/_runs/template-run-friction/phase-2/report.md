## Status: DONE
## Summary: The tool gate now opens when every state file of a standalone plan has a current plan receipt. I added two tests.
## Concerns: none
## Files changed:
- `plugins/agents-core/hooks/coordinator-tools.sh` (+6/-0)
- `plugins/agents-core/hooks/tests/test-hooks.sh` (+2/-0)
- No source of a generated file was touched, so I did not run `build.py`. `hooks.codex.json` shows in the diff, but that is P3's change.

## Test
`bash plugins/agents-core/hooks/tests/test-hooks.sh`: 1218 passed, 0 failed.

## Done when
- A coordinator whose standalone plan has a current receipt can use Bash before the Stop: met. The marker must be well-formed with no `task` lines, and every `state` file must pass `lib/plan_receipt.py`. The task path is untouched.
- An armed plan with no receipt, or a state or plan file changed after it, stays fenced: met. The existing "checkout writes still belong to workers" case still passes. The new stale-receipt case is also fenced.
- Both cases are tested: met. The tests are "a current plan receipt opens the tools before the Stop" and "a stale plan receipt keeps the tools fenced".

## Steps left for the worker
Run `run-all.sh` once for the wave. Nothing else.

## Not checked
The accepted race with a running closeout worker is not exercised, as the plan states.

Report: docs/_plans/_runs/template-run-friction/phase-2/report.md