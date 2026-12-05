# Brief: phase 1 (P1)

Plan: docs/_plans/subagent-token-efficiency.md. Work only in your lane worktree; commit nothing (the coordinator commits). Never `git commit -a`, never push.

## Phase P1 — Recurring checks as jobs (text)

Shape: `dispatch-first/SKILL.md` rule 1 equal or shorter; `context-budget.md` at most +10 lines; no code.

- Pattern in `context-budget.md` (the check passed as arguments, so its own quotes survive `shlex.join`):
  `at job run --name <check> -- sh -c 'f=1; while :; do o=$("$@" 2>&1) || { echo "$o"; exit 1; };
  [ -z "$f" ] && [ "$o" != "$p" ] && { echo "$o"; exit 0; }; f=; p=$o; sleep <seconds>; done' check <cmd…>`,
  then one background Bash `at job wait <check> --timeout <seconds>`; on its notice, read the output once,
  act, start the job again. The check prints only stable fields (no timestamps or elapsed time).
- `dispatch-first` rule 1: drop "a CI or lab wait"; add the job rule with a pointer.
- Pilot: one live repeated check (e.g. a CI run or a fleet status command) in a probe session.

## Done when

- `context-budget.md` §"Waiting and status reads" has a recurring-check pattern: a job that loops the check, stays silent while output is unchanged, and exits with the new output on a change or failure; the main thread waits on it with one background `at job wait N --timeout <hours>` so the completion notice wakes it. Piloted once on a live repeated check; the pilot shows no model turn between changes.
- `dispatch-first` rule 1 no longer lists waits; it says a wait or recurring check is a job and points at `context-budget.md`.

## Pilot (part of this phase)

Pilot the job pattern live with `at job run` on a check whose output you change once, e.g. `cat` of a scratch file under /tmp/claude-1000/s/100253352197/scratchpad. Confirm the wait (`at job wait`) exits on the change and stays silent otherwise (no output while unchanged). Record the result in the report.

## Scope fence

Edit only:
- plugins/agents-core/skills/dispatch-first/SKILL.md
- plugins/agents-core/skills/execute-plan/references/context-budget.md

Anything else: stop and report NEEDS_CONTEXT.

## Checks

Run in the lane worktree: `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh`.

## Report contract

Reply with:
- `## Status: DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED`
- files changed
- checks run, each with command, exit status and result
