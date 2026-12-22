Changed, under `plugins/agents-core/skills/`, each now `owner-only: <class>: <item> | reply: <answer>`:
- `execute-plan/SKILL.md:68`
- `execute-plan/references/run-state.md:126`, `:157`
- `unattended-run/SKILL.md:131`, `:235`
- `subagent-protocol/references/peer-check.md:125` (`acceptance:` example)

`plugins/agents-tasks/skills/supervise/SKILL.md:31` keeps `token budget`: a `grants.py` tool item, not a class, and it has `| reply:`.

`context-budget.md:21` needed no change: it already says `Run: HANDOFF` (`run-guard.sh:585`, supervised `:321-330`). No `Run: BLOCKED owner:` form remains in skills or seed.

`build.py --check` 0; `test_skill_commands.py` 1 (`at pr ready`, `at ruling`).

Lines: seed 198; execute-plan 407; unattended-run 271; subagent-protocol 297; git-discipline 200.

## Status: DONE_WITH_CONCERNS
## Summary: stop-line forms typed, uncommitted
## Concerns: two other-lane commands still fail
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-8/report.md
