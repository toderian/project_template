I fixed all 8 findings and every check passes: test-hooks 432/0, test-at 420/0, test_task_brief OK, test_task_run OK, `build.py --check` ok, test_codex_compat OK. The hook stays within budget at +19/-2 against BASE (net +17).

- **Items 1, 2, 4, 5 (hook):** 5 new tests, all failing before the hook change.
  - The send-back line now uses single quotes, and a test checks the stderr text.
  - The write uses `set -C`, so an existing file or symlink is never overwritten. A `state.md` name is refused.
  - The awk now uses the same status regex as the gate.
  - The target must resolve (`realpath -m`) inside the cwd's `docs/`, which refuses a symlinked directory.
  - I dropped the `-d` check and the dead `//*` branch. A missing directory is still skipped because the write fails silently; its test stays.
- **Items 3 and 6:** the brief text (`task_brief.py`) and `implementer.md` now cover both cases. A prompt naming `Report: <path>` gets the full reply saved by the hook. A prompt naming `Report path:` (what `at task run` sends) means the implementer writes the file and replies in at most 15 lines, as before. `task_run.py` is unchanged. Each fix has a test that fails without it.
- **Item 7:** `runtime-claude.md` now says to run the jq line only after the completion notice.
- **Item 8:**
  - `subagent-protocol` is reworded.
  - `run-state.md` now describes how `report.md` is saved and lists `report-fix-R.md`.
  - `runtime-codex.md` and the fix-round prompt in `briefs.md` name the earlier reports. `briefs.md` is 234 lines and 15919 bytes, below the original 16245.
- Because the hook now never overwrites, I added one line to SKILL step 6: delete a stale report before re-dispatching the same prompt.

## Status: DONE_WITH_CONCERNS
## Summary: All 8 round-1 findings fixed with tests; hook net +17 vs BASE; all named checks green.
## Concerns: macOS `realpath` may not support `-m`; there the hook skips the save and the orchestrator saves the reply with jq. Re-dispatching the same prompt is refused while an old report exists, so the orchestrator must delete the stale file first.
## Files changed: plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/agents/implementer.md, plugins/agents-core/codex/agents/implementer.toml (generated), plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py, scripts/tests/test_task_brief.py, scripts/tests/test-at.sh, plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/{briefs.md,runtime-claude.md,runtime-codex.md,run-state.md}, plugins/agents-core/skills/subagent-protocol/SKILL.md
## Not checked: no live SubagentStop run with a real `cwd`; full `run-all.sh` not run.