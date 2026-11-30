# Phase 2 brief: status without a model turn

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan: docs/_plans/run-cost-and-owner-signal.md.
Read the plan's "Constraints" section and "### Phase 2" section in full; they are the spec. Other phases are context only.

## This phase

Checklist (plan Phase 2 steps 1-5 and its Checks):
- [ ] `at task status [<TASK-ID>...]`: open runs from docs/tasks_manager/_runs/*/state.md, docs/_plans/_runs/*/state.md and the `state` lines of run-guard markers whose cwd is this repo; rows parsed with task_run.State; one line per run (id, committed/total, current row + state, last Note: cut 80, last stop kind + text cut 80 of any armed session); no model call. With ids, only those runs.
- [ ] `at run-guard status --line --session <id>`: prints `run <ids> · <kind> <text 60 chars>` or nothing.
- [ ] seed/statusline.sh: reads session_id from its input, tests inline that the marker exists in the guard dir (same dir rule as at.py run_guard_dir: AGENTS_RUN_GUARD_DIR, else XDG_STATE_HOME/agents-template/run-guard, else ~/.local/state/...), calls `at run-guard status --line` only then, prints it as an extra line.
- [ ] Step 4 evidence first: confirm the Claude Code statusLine input carries session_id (docs at https://code.claude.com/docs/en/statusline, or the hooks/statusline docs). If it does not, drop the statusline step and say so.
- [ ] execute-plan SKILL.md: status reply starts `<parent or run id> › <child> phase N: <row state>`, then the `Needs you:` line when a question is open (Phase 1 added that line rule; extend it, do not duplicate).
- [ ] README: one short entry for `at task status` where the at commands are listed.
- [ ] Tests per the plan's Phase 2 Checks (test-at.sh for status and --line; a statusline test with a stub `at` on PATH that fails if called when no marker exists — put it where statusline is already tested, grep scripts/tests and plugins/agents-core for statusline tests).

Shape: at most 90 new lines of Python, at most 12 lines of shell in statusline.sh, no new module unless task_report.py cannot hold it.

## Orchestrator notes

- Work mode default-branch, autonomy L1. BASE 792bda5.
- Scope fence: plugins/agents-core/lib/at.py, plugins/agents-core/lib/task_report.py, plugins/agents-core/lib/task_run.py (read; edit only if State needs a tiny accessor), plugins/agents-core/seed/statusline.sh, plugins/agents-core/skills/execute-plan/SKILL.md, README.md, scripts/tests/test-at.sh, the existing statusline test file if any.
- `at task` subcommands dispatch through cmd_task in at.py (~line 1397); run-guard status is in cmd_run_guard (~1436). Marker format is documented at the top of plugins/agents-core/hooks/run-guard.sh (task/state/meta lines; <session>.status key=value).
- Decision lines in docs/_plans/_runs/run-cost-and-owner-signal/state.md apply.
- Do not run the whole suite; run test-at.sh (~25 s) and the statusline test.
