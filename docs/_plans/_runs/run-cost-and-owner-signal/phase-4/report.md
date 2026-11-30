Phase 4 is implemented and all four checks the brief names pass. A subagent's reply that names a valid `Report: <path>` is now written to that file byte for byte by the stop hook. Nothing is committed.

## Test plan
| Behaviour | Layer | Test (`test-hooks.sh`) |
|---|---|---|
| Valid `docs/_plans/_runs/x/phase-1/review.md` is written byte for byte | hook | `report: a valid Report: path passes the stop`, `report: the reply is written byte for byte` (the only test that was red before the hook change) |
| Absolute, `..`, non-.md, outside `_runs/`, missing directory are skipped; the stop still passes | hook | `report: <name> is skipped…` (5-case loop), `report: no skipped path was written` |
| No status block: sent back, nothing written | hook | `report: a reply without a status block is sent back` / `…writes nothing` |
| No `Report:` line: nothing written | hook | `report: a reply without Report: passes` / `…writes nothing` |

No fixtures were added. `check()` moved earlier in the file so the status section can use it.

## Changes (lines vs Shape)
- `require-subagent-status.sh`: +16/-1 (limit +25). It saves to the first `Report:` line after the status line, skipping symlink targets. It writes with `jq -j`, so the file holds exactly the message's bytes, with no added newline. A missing `cwd` or any write error fails open. The send-back text now asks for the `Report:` line instead of saying "the full report goes to the report path".
- Agent files: reviewer +1, security-auditor +1, plan-critic +1, implementer +0 (limit +3 each). Implementer line 51 changed: when `Report:` is named, the reply is the full report, not a 15-line summary. `build.py` regenerated the 4 `codex/agents/*.toml`.
- `briefs.md`: 234 lines and 16245 bytes before, 234 lines and 15877 bytes after.
  - The rule is stated once in the header, and every prompt has a `Report: <path>` line.
  - Each `Report:` line holds only the path, so an agent copying it gives a path the hook accepts.
  - Fix rounds now report to `report-fix-<R>.md`, because the hook overwrites the file and the old "append to report.md" no longer works.
- `execute-plan/SKILL.md` step 6: +5/-2. The hook saves the reply; the orchestrator checks the file exists and falls back to the jq line, never retyping. Peer runs point at their `--out` file.
- `runtime-claude.md`: +4/-1. I used a different jq line from the one in the brief: it takes the last assistant text block and avoids the awk problem the brief flagged. I tried it on 2 real finished `a*.output` files and it extracted the final reply each time.
  `jq -js '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text] | last // empty' <output_file> > <path>`
- `subagent-protocol/SKILL.md`: +3/-4. One bullet states the `Report:` rule and points to `briefs.md`.

Checks: `test-hooks.sh` 427 passed, 0 failed; `test-at.sh` 419 passed, 0 failed; `build.py --check` ok; `test_codex_compat.py` 9 OK.

## Status: DONE_WITH_CONCERNS
## Summary: The SubagentStop hook saves a reply to its validated `Report:` path; agent cards, briefs and execute-plan say so; tests added.
## Concerns: (1) `task_brief.py` still writes `Report path:` into `brief.md` (outside the scope fence). That label does not trigger the save, because the hook only reads the subagent's reply. (2) The fix-round report filename changed to `report-fix-<R>.md`; please confirm. (3) The final-review prompt names `final-review-1.md`, and peers use their `--out` file per SKILL step 6.
## Files changed: plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/agents/{reviewer,plan-critic,security-auditor,implementer}.md, plugins/agents-core/codex/agents/{reviewer,plan-critic,security-auditor,implementer}.toml (generated), plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/{briefs.md,runtime-claude.md}, plugins/agents-core/skills/subagent-protocol/SKILL.md
## Not checked: no live session has confirmed that Claude Code's SubagentStop input carries `cwd` as the repo root. The full `run-all.sh` suite was not run.