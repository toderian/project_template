# Seed line-budget repair

## Test plan

| Behaviour | Layer | Test |
|---|---|---|
| Heavily migrated AGENTS.md stays at 200 lines or fewer | CLI test | existing heavy-migrate case in `scripts/tests/test-at.sh`; no new test |

## Result

`plugins/agents-core/seed/AGENTS.md`: 198 lines before, 193 after. 5 joins, 0 rewordings.
Text with whitespace collapsed is identical before and after.

Joins (line numbers of the original file):

| Join | Where | Joined length |
|---|---|---|
| line 27+28 joined | Operating loop, **Test** | 130 |
| line 39+40 joined | Principles, **Evaluation-driven** | 149 |
| line 147+148 joined | Repository conventions, `.prompts/` | 148 |
| line 154+155 joined | Repository conventions, `tools/python/` | 158 |
| line 197+198 joined | People and coordination, TODO-FILL comment | 148 |

Width: the widest line in the file is 214 (a table row). The widest non-table line was 154; the `tools/python/` line is now 158.

## Checks

| Command | Result |
|---|---|
| `python3 scripts/build.py` | `build: ok`, no file regenerated |
| `python3 scripts/build.py --check` | `build: ok` |
| `at job run --wait --name seed-trim-runall -- bash scripts/tests/run-all.sh` | rc=1, 893s |
| `python3 scripts/tests/test_run_watch.py -k parked_session_that_died` | OK |

`test-at: 1032 passed, 0 failed`, including the case that failed before.

Failing steps in `run-all.sh`:

1. `bash plugins/agents-core/hooks/tests/test-hooks.sh` (1732 passed, 1 failed): `coordinator: every at verb is classified for the coordinator fence`. The `at` verb list now contains `context`, which the expected list lacks. Caused by the other workers' phase work (`at.py`), not this edit.
2. `python3 scripts/tests/test_run_watch.py`: `test_a_parked_session_that_died_gets_one_dead_event_and_a_live_one_the_idle_notice`. Passes when run alone. It has a 5 s wait, so load timing is the likely cause (not proven). The test file has no reference to the seed.

Log: `~/.local/state/agents-template/jobs/7a1808d9e75c/seed-trim-runall/log`

## git diff --stat (whole tree; only the seed file is from this task)

```
 docs/_plans/_runs/cache-ttl-holders/state.md |   2 +-
 docs/_plans/cache-ttl-holders.md             |   1 +
 plugins/agents-core/lib/at.py                |  16 ++
 plugins/agents-core/lib/context_profile.py   | 306 +++++++++++++++++++++++++++
 plugins/agents-core/seed/AGENTS.md           |  15 +-
 scripts/tests/run-all.sh                     |   3 +-
 scripts/tests/test_context_profile.py        | 211 ++++++++++++++++++
```

## Open

The pre-commit hook still blocks commits until failure 1 is fixed: the phase that adds `at context` must classify the verb for the coordinator fence.
