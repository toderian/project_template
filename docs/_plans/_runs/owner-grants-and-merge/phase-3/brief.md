# Phase 3 brief: `BLOCKED` only for owner-only items (single session)

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read in full: "Goal", "Constraints", "Phase 3",
"Decisions" (D7 especially). Phases 1-2 are done (commits 4388457, 0e8d7d8): read
plugins/agents-core/lib/grants.py (`owner_only_match`, `at grant check owner-only`) and the
`Merge pending:` / `Stack:` lines `at pr merge|stack` write (plugins/agents-core/lib/pr_merge.py).
Phases 4-7 are context only.

## Checklist
Every step and every check under "### Phase 3" in the plan.

## Orchestrator notes
- Work mode default-branch on master; autonomy L1 (edit and test only; no commit).
- Scope fence:
  - plugins/agents-core/hooks/run-guard.sh (the strict check; keep the existing guard behaviour
    unchanged for runs with no grant and no `### Unattended run` section)
  - plugins/agents-core/skills/execute-plan/SKILL.md (the "Run to the end" stop vocabulary; keep
    edits short, the file is near its 500-line budget)
  - plugins/agents-core/skills/execute-plan/references/run-state.md
  - plugins/agents-core/skills/unattended-run/SKILL.md (default `Owner only:` line; a merge is
    never a stop)
  - plugins/agents-core/hooks/tests/test-hooks.sh
- Interfaces from earlier phases:
  - "Strict" = any armed task has an `### Unattended run` section, or `at grant show <TASK>` reports
    any grant record (merge or level) for an armed task. Call `at`/grants through a 5 s `timeout`;
    on timeout or error the Stop check fails open (today's behaviour).
  - `owner-only:` reasons are matched with `at grant check owner-only --reason R --line L` (exit 0
    match). The line is the task's `Owner only:` line from its `### Unattended run` section; for a
    plan without the ledger (state.md path armed), look in the plan file named by `task_file:`.
  - A merge is never a stop reason in ANY run (D7), strict or not: `Run: BLOCKED merge: …` or a
    BLOCKED naming a PR URL is sent back with the `at pr stack` hint, counted like any send-back.
  - When every row is committed and only `Merge pending:` lines remain, the run is done; the final
    notification (DONE) lists the pending PR urls ("N merges wait for you: …").
  - `AGENTS_SUPERVISOR` set → no strict check here (Phase 5 covers workers).
- Send-back cap (MAX_SENT_BACK=5) stays; a real owner-only stop the `Owner only:` line misses still
  gets through after the cap.
- No downstream names. Bash, jq, stdlib python3 only. Target about 200 changed lines.
- Run test-hooks.sh only.
