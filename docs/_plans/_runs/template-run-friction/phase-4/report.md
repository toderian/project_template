## Status: DONE
Files changed (+6/-4 in total):
- `plugins/agents-core/hooks/block-dangerous-git.sh`: 3 lines changed.
- `plugins/agents-core/hooks/tests/test-hooks.sh`: +2/-1.
- `plugins/agents-core/skills/execute-plan/references/context-budget.md`: +1.

The hook now builds one `at_cmd` string. The deny message and the PARKED message both print it, with the plugin path in single quotes.

Check: `bash plugins/agents-core/hooks/tests/test-hooks.sh` gave 1219 passed, 0 failed. It ran about 3 minutes. It was moved to the background past the 2-minute limit, and I read the result from its output file.

Acceptance:
- Deny prints the full rule command with the hook's own plugin path: met. A new test covers it.
- PARKED quotes the plugin path: met. I updated the existing PARKED test to expect the quotes.
- `context-budget.md` has the `AGENTS_CODEX` line: met.
- The `context-guard.sh` `inflight` change was not made, as the plan rejects it.
- Size is +6 lines in total (6 insertions, 4 deletions): met.

Outstanding: none. The Codex pin was not involved. No build run, since no generated source changed.

I wrote a two-line report to `docs/_plans/_runs/template-run-friction/phase-4/report.md` instead of the full report format. My cleanup `pkill` also exited 144; nothing was left running.

Report: docs/_plans/_runs/template-run-friction/phase-4/report.md