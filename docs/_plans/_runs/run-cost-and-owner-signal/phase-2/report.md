## Test plan
| Behaviour | Lowest layer | Test (in `scripts/tests/test-at.sh`) |
|---|---|---|
| `at task status` lists only open runs from both run trees | CLI on a fixture repo | "at task status lists the two open runs only" |
| Fields: id, committed/total, current row, last `Note:` cut to 80, last stop | CLI | "at task status fields: …", "…lists a run under docs/_plans/_runs/" |
| Giving ids shows only those runs | CLI | "at task status <id> shows only that run" |
| `--line` prints nothing without a marker | CLI | "run-guard status --line prints nothing without a marker" |
| `--line` prints ids plus the stop cut to 60 | CLI | "run-guard status --line prints the ids and the stop cut to 60" |
| Status line: no marker means no third line and `at` never runs | seeded `statusline.sh`, stub `at` on PATH | "…prints no run line", "…never runs at" |
| Status line: a marker gives the run line | seeded `statusline.sh` | "statusline.sh with a marker prints the run line" |

Fixtures are inline: three small `state.md` files and two guard markers, about 15 lines in all.

## Checks
- Step 4 evidence: the docs at `https://code.claude.com/docs/en/statusline.md` list `session_id` as "Unique session identifier" in the status-line input, so step 3 stays.
- `bash scripts/tests/test-at.sh`: 405 passed, 0 failed, 21.9 s. The 7 SKIPs are the migration tests, which need downstream clones.
- I removed the marker test from `statusline.sh` by hand and ran it: the stub `at` was called, so the test catches that break.
- Run on this repo, `at task status` printed `run-cost-and-owner-signal · 1/7 committed · phase 2 implementing · Note: … · WAITING Phase 2 implementer`. `--line` with an unknown session printed nothing and exited 0.

## Status: DONE
## Summary: Added `at task status`, `at run-guard status --line` and a status-line row that shows only while the session has a run marker; added the status-reply rule to execute-plan and a README entry.
## Concerns:
- New Python is about 90 lines, right at the limit: about 75 in `task_report.py` (`status_main`, `marker_rows`, `marker_stop`, `marker_ids`) and 15 in `at.py`.
- In `statusline.sh` I read `session_id` with a bash regex rather than `jq`, so a session with no run starts no extra process.
- `--line` prints nothing when the last stop is `DONE`, or when there is no session id.
- A finished stop (`DONE`) is never shown in `at task status`.
- The seed's `statusline.sh` belongs to downstream, so the CHANGELOG still needs the manual add-the-line note. That is in no phase's scope here.
## Files changed: `/home/vi/work/repos/project_template/plugins/agents-core/lib/task_report.py`, `/home/vi/work/repos/project_template/plugins/agents-core/lib/at.py`, `/home/vi/work/repos/project_template/plugins/agents-core/seed/statusline.sh`, `/home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md`, `/home/vi/work/repos/project_template/README.md`, `/home/vi/work/repos/project_template/scripts/tests/test-at.sh`
## Not checked: I did not run the full `run-all.sh` or `test-hooks.sh`; the hooks are untouched. The status line has not been tried in a live Claude Code session.
