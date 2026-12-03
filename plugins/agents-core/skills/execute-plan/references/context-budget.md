# Context budget (step 5)

In a repo with `.claude/settings.json` or `.claude/settings.local.json` setting
`autoCompactWindow`, Claude compacts and the run guard has no budget stop unless
`git config agents.contextBudget` is set explicitly. After compaction, re-read `state.md` before
the next row. Otherwise, past ~150k tokens of context (`git config agents.contextBudget`), do not start
another phase. Finish the current one (commit, close the row), add `Note: handoff: <next row; open
findings files; anything a fresh session needs that is not in the file yet>` to `state.md`, commit it,
and end the turn on the line `Run: HANDOFF`. A fresh session resumes from the file
([run-state.md](run-state.md) §"Resume"). In an armed run the context guard
enforces this: after a commit past the budget it says so, and from then on it refuses `at task brief`
and a hand-written `brief.md` until compaction brings context under budget or a re-arm clears it.
Without a supervisor the owner is notified to clear the session and start
`agents-core:execute-plan <TASK-ID>` again; under a supervisor (`AGENTS_SUPERVISOR` set) the supervisor starts the fresh session.
Where the guard is not armed (`at run-guard arm` exited 3), keep the budget by hand: finish the
phase, write the `Note: handoff:` line, commit, and end the turn on
`Run: BLOCKED context budget: start a fresh session and run agents-core:execute-plan <ids>` so the owner sees it.
