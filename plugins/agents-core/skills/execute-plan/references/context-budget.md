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

## Waiting and status reads

Every wake re-reads the whole context, so a wait costs tokens per wake, not per minute.

- Wait for a subagent or a background job in one blocking wait, with the longest timeout the harness
  allows (up to one hour). When it expires and the job still runs, wait again the same way.
- Never poll a running job with short waits, and never re-read its log on a timer. Read the log once,
  after the job ended or its wait expired.
- Read state through the command that already summarises it, not by parsing files or calling `git
  worktree` and `gh` by hand: `at task report --usage <TASK-ID>...` (verdicts, follow-ups, usage),
  `at task status` (checkpoints), `at sup status --json` (a supervised pack), `at sup worktree <TASK-ID>`
  and `at sup land <TASK-ID>` (a supervised task's worktree and landing), `at pr status|merge|stack`
  (pull requests).
