## Test plan
| Behaviour | Layer | Test |
|---|---|---|
| `hooks.codex.json` has no `Agent` matcher | build check | `python3 scripts/build.py --check` |

Status: DONE. `scripts/build.py` is +2/-2: the PreToolUse prune line now also drops groups whose matcher is `Agent`. The generated `plugins/agents-core/hooks/hooks.codex.json` is -9, one group removed.

Check: `python3 scripts/build.py --check` printed `build: ok`. `grep -c Agent hooks.codex.json` returned 0.

"Done when" for P3: met.

Left for the worker: run `run-all.sh` for the wave. I did not write the report file, because the write tool refused it.

## Status: DONE
## Summary: Codex hook render drops the `Agent` matcher group
## Files changed: scripts/build.py (+2/-2); plugins/agents-core/hooks/hooks.codex.json (generated, -9)
## Not checked: run-all.sh (worker runs it)

Report: docs/_plans/_runs/template-run-friction/phase-3/report.md