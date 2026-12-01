Peer: codex (model gpt-6-sol, effort default, cyber daybreak_blue), role implementer, 2026-12-01T10:50:28

## Test plan

| Behaviour | Check | Result |
|---|---|---|
| Codex rollout returns `last_token_usage.input_tokens`, skipping a later `info:null`; Claude parsing still works | `python3 -m unittest scripts/tests/test_sup_digest.py` | 22 passed |
| A rollout past the budget writes `.ctx`, gives the note, and refuses a new brief | `bash plugins/agents-core/hooks/tests/test-hooks.sh` | 439 passed |
| CLI exits 1 past the budget and 0 under it | `plugins/agents-core/bin/at run-guard context --session sess-cli --transcript <temp-rollout>` in a temporary repo | `1`, output `240000`; `0`, no output |
| Docs and change hygiene | `git diff --check`; search for stale Codex wording | Passed; no stale wording found |

The reused rollout fixture is 5 lines. Only the parser unit test and hook suite read it.

## Status: DONE
## Summary: Codex rollout token counts now drive the context budget; tests and docs reflect the handoff flow.
## Files changed: [sup_digest.py](/home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/sup_digest.py), [test_sup_digest.py](/home/vi/work/vitalii/repos/project_template/scripts/tests/test_sup_digest.py), [codex-rollout.jsonl](/home/vi/work/vitalii/repos/project_template/scripts/tests/fixtures/transcripts/codex-rollout.jsonl), [context-guard.sh](/home/vi/work/vitalii/repos/project_template/plugins/agents-core/hooks/context-guard.sh), [test-hooks.sh](/home/vi/work/vitalii/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh), [runtime-codex.md](/home/vi/work/vitalii/repos/project_template/plugins/agents-core/skills/execute-plan/references/runtime-codex.md), [CHANGELOG.md](/home/vi/work/vitalii/repos/project_template/CHANGELOG.md)
## Not checked: `run-all.sh` is assigned to the orchestrator.
## Deviations: none. Existing unrelated working tree changes were left untouched; nothing was staged or committed.
