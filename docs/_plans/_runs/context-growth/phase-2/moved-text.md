# Moved text — phase 2 (old `SKILL.md` at 382ae54 against the new `SKILL.md` and its 4 references)

Method: the old file is split into sentences (at `.!?:`) and list items, headings and table rows, with whitespace normalised;
each unit is searched as a substring of each new file (list markers stripped, `](references/` read as `](`). Script not committed.

Old units: 294. Found word for word: 252. Not found word for word: 42 (21 differ only in the `references/` link prefix, 21 differ otherwise).
All new paths are under `plugins/agents-core/skills/execute-plan/`.

## Not found: differs beyond the link prefix

- old line 59 (similarity 0.65) → `SKILL.md:61`
  - old: After dispatch, wait for the workers in the open turn: one blocking wait, never a poll ([references/context-budget.md](references/context-budget.md) §"Waiting and status reads").
  - new: **Waiting.** After dispatch, wait for the workers in the open turn: one blocking wait, never a poll.
- old line 72 (similarity 0.89) → `SKILL.md:70`
  - old: Every unsupervised armed run accepts only this form, `<class>` a default class (`agents-core:unattended-run`, "Default decisions"; a supervised worker writes no class, see there).
  - new: **What `BLOCKED` accepts.** Every unsupervised armed run accepts only the `owner-only:` form, `<class>` a default class (`agents-core:unattended-run`, "Default decisions"; a supervised worker writes no class, see there).
- old line 87 (similarity 0.73) → `SKILL.md:85`
  - old: While unblocked guarded work is open, the PreToolUse hook refuses `AskUserQuestion` in any armed run: park the question (`Note: parked: owner-only: …`, `Needs you:` above `Run:`) and continue; self-rule (`Ruling:`) only a review cap or a fix-or-defer question; baseline acceptance, merges and evidence loss stay the owner's and parked.
  - new: While unblocked guarded work is open, the PreToolUse hook refuses `AskUserQuestion` in any armed run: park the question (`Note: parked: owner-only: …`, `Needs you:` above `Run:`) and continue.
- old line 87 (similarity 0.91) → `references/run-to-end.md:15`
  - old: Unblocked means a row that is implementing, reviewing or fixing, or pending with no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask.
  - new: For the `AskUserQuestion` refusal, unblocked means a row that is implementing, reviewing or fixing, or pending with no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask.
- old line 108 (similarity 0.93) → `SKILL.md:104`
  - old: "Large mode" below is `risky`; "small mode" covers `small` and `normal`.
  - new: "large mode" is `risky`, "small mode" covers `small` and `normal`.
- old line 149 (similarity 0.80) → `references/start-steps.md:55`
  - old: Unrelated dirty changes outside the phase scope stay untouched (stage with explicit pathspecs); inside files the phase must edit: stop and ask.
  - new: Unrelated dirty changes outside the phase scope stay untouched (stage with explicit pathspecs).
- old line 166 (similarity 0.72) → `references/start-steps.md:72`
  - old: The guard ends itself when the tasks are archived; `at run-guard disarm` is the owner's.
  - new: The guard ends itself when the tasks are archived.
- old line 208 (similarity 0.95) → `references/phase-loop.md:17`
  - old: **Implement.** Dispatch one scoped `implementer` (resume per `agents-core:dispatch-first`) with a one-line prompt naming `prompt-implementer.md`.
  - new: Dispatch one scoped `implementer` (resume per `agents-core:dispatch-first`) with a one-line prompt naming `prompt-implementer.md`.
- old line 214 (similarity 0.97) → `references/phase-loop.md:26`
  - old: **Package.** `at task phase package <TASK-ID> N` stages the tree, writes `diff.patch` (git-ignored, regenerable), `size.md` (`Flagged:` marks growth that needs a reason) and one prompt file per review the policy requires, and sets the row to `reviewing`.
  - new: `at task phase package <TASK-ID> N` stages the tree, writes `diff.patch` (git-ignored, regenerable), `size.md` (`Flagged:` marks growth that needs a reason) and one prompt file per review the policy requires, and sets the row to `reviewing`.
- old line 227 (similarity 0.62) → `references/phase-loop.md:42`
  - old: **Review**, read-only.
  - new: Read-only.
- old line 243 (similarity 0.83) → `references/phase-loop.md:61`
  - old: **Fix loop**, effective gate cap, default two rounds.
  - new: Effective gate cap, default two rounds.
- old line 251 (similarity 0.94) → `references/phase-loop.md:69`
  - old: **Structural-round rule** (when a third round runs): when rounds 1 and 2 each grew the same code file, round 3 uses the structural prompt (briefs.md §"Fix prompts") on the strongest model; if it still grows the file, row → `blocked` with a note naming the shape problem, ask nothing, and go on with independent work; never adjudicate it away with a `Ruling:`.
  - new: **Structural-round rule** (when a third round runs): when rounds 1 and 2 each grew the same code file, round 3 uses the structural prompt (briefs.md §"Fix prompts") on the strongest model; if it still grows the file, row → `blocked` with a note naming the shape problem, ask nothing, and go on with independent work.
- old line 255 (similarity 0.73) → `SKILL.md:164`
  - old: **Adjudicate at the cap.** At a cap or ceiling the run records a `Ruling:`, files follow-ups and continues; it parks an item only when it is owner-only.
  - new: **Adjudicate at the cap.** Only at a cap or ceiling: file follow-ups, write a `Ruling:` per still-open finding in `state.md` and continue; park an item only when it is owner-only.
- old line 260 (similarity 0.59) → `references/phase-loop.md:79`
  - old: Then file each still-open finding as a follow-up (`phase-N/followups.md`; closeout turns them into tasks), record a `Ruling:` line for each in `state.md` through the execution worker, and continue.
  - new: The follow-ups go to `phase-N/followups.md` (closeout turns them into tasks); the execution worker writes each `Ruling:` line.
- old line 262 (similarity 0.46) → `references/phase-loop.md:32`
  - old: A remaining required failure stays blocking.
  - new: No commit until every required reply is in.
- old line 262 (similarity 0.51) → `SKILL.md:165`
  - old: A finding whose acceptance loses data or evidence needs the owner's ruling in chat (`agents-core:subagent-protocol` §"Fix loop"), not yours.
  - new: Three things you never rule away: a finding whose acceptance loses data or evidence (the owner's ruling in chat), a remaining required failure (stays blocking) and a structural-round block.
- old line 266 (similarity 0.79) → `references/phase-loop.md:85`
  - old: **Verify and record.** After a repair, run the failing case first.
  - new: After a repair, run the failing case first.
- old line 276 (similarity 0.99) → `references/phase-loop.md:98`
  - old: **Commit.** `at task phase commit <TASK-ID> N --type T --summary TEXT [--why TEXT]` (the worker adds `--check CMD`) runs the checks to `checks.log`, ticks the phase, appends the execution-log entry (what changed, verdicts, rulings, the `Total:`/`Flagged:` lines of `size.md`), syncs the ledger, stages the scoped files, task or plan and run directory with explicit pathspecs, commits in the format of `agents-core:git-discipline` and sets the row `committed` with its SHA.
  - new: `at task phase commit <TASK-ID> N --type T --summary TEXT [--why TEXT]` (the worker adds `--check CMD`) runs the checks to `checks.log`, ticks the phase, appends the execution-log entry (what changed, verdicts, rulings, the `Total:`/`Flagged:` lines of `size.md`), syncs the ledger, stages the scoped files, task or plan and run directory with explicit pathspecs, commits in the format of `agents-core:git-discipline` and sets the row `committed` with its SHA.
- old line 285 (similarity 0.91) → `references/phase-loop.md:108`
  - old: **Re-validate the remaining plan.** After a row closes, after a scope change, and before any `Cost: high` step: drop each remaining step that existing evidence covers or whose `Needed-if:` is false, with a `Decision: drop` line, as in [references/revalidate.md](references/revalidate.md).
  - new: After a row closes, after a scope change, and before any `Cost: high` step: drop each remaining step that existing evidence covers or whose `Needed-if:` is false, with a `Decision: drop` line, as in [revalidate.md](revalidate.md).
- old line 298 (similarity 0.41) → `references/phase-loop.md:96`
  - old: Run step 5.12 first.
  - new: ## 5.10 Commit
- old line 349 (similarity 0.60) → `SKILL.md:190`
  - old: An unavailable reviewer or peer is a capability blocker and consumes no repair.
  - new: Only a failed check, a `(diff)` critical finding or an unmet criterion starts the bounded final repair; an unavailable reviewer or peer is a capability blocker and consumes no repair.

## Not found: only the `references/` prefix left the link text and target

| Old line | Now at | Unit starts |
|---|---|---|
| 106 | `references/start-steps.md:15` | Choose the rung and review tier with [references/rungs.md](references/ |
| 113 | `references/start-steps.md:21` | A worker may launch `at task run <TASK-ID> [--mode small/normal/risky/ |
| 115 | `references/start-steps.md:23` | A pasted plan or `docs/_plans/` file without `agents-tasks` uses the s |
| 117 | `references/start-steps.md:25` | The execution worker resolves the review decision before the first rev |
| 127 | `references/start-steps.md:35` | **Resume check.** If `docs/tasks_manager/_runs/<TASK-ID>/state.md` exi |
| 143 | `references/start-steps.md:50` | Otherwise resolve each repo's work mode, branch and effective autonomy |
| 167 | `references/start-steps.md:73` | When the task's `### Unattended run` section says `Watch: on`, arm wit |
| 180 | `references/start-steps.md:85` | Dispatch a read-only `plan-critic` on the strongest model with the bri |
| 221 | `references/phase-loop.md:33` | The same fan-out as step 6's final round ([references/review-gates.md] |
| 232 | `references/phase-loop.md:47` | [references/runtime-claude.md](references/runtime-claude.md) §"Failure |
| 236 | `references/phase-loop.md:51` | Size the review to the phase ([references/review-gates.md](references/ |
| 256 | `references/phase-loop.md:75` | Rounds past the cap (two by default) exist only under `at task run`, a |
| 274 | `references/phase-loop.md:93` | [references/context-budget.md](references/context-budget.md) §"Waiting |
| 304 | `references/final-steps.md:11` | an `execution-worker` that starts each of these as its own background  |
| 314 | `references/final-steps.md:21` | Wait once per lane ([references/context-budget.md](references/context- |
| 334 | `references/final-steps.md:41` | A code diff that spans two or more path areas also gets the fan-out ro |
| 340 | `references/final-steps.md:47` | **Every rung that ends with code commits** (small mode too) gets the p |
| 347 | `references/final-steps.md:54` | A failed check, `(diff)` critical finding or unmet criterion starts th |
| 361 | `references/final-steps.md:67` | **Every repo, one report.** "Finalize it" and "open the PRs" cover eac |
| 372 | `references/final-steps.md:77` | It checks a declared `health` with `at lease resources --health` and r |
| 387 | `references/final-steps.md:92` | A standalone plan closes with the plan receipt ([references/run-state. |

## Units now in two places (exact text)

- `SKILL.md:106`, `references/start-steps.md:29`: Resolve and normalize the input
- `SKILL.md:114`, `references/start-steps.md:47`: Resolve repo scope, branch policy and autonomy
- `SKILL.md:121`, `references/start-steps.md:53`: Protect the worktree and open the run
- `SKILL.md:129`, `references/start-steps.md:83`: Architecture review (large mode only)
- `references/phase-loop.md:93`, `references/run-to-end.md:7`: [context-budget.md](context-budget.md) §"Waiting and status reads".

Count: 5. Four are step headings shared by the `SKILL.md` entry and its reference.

## Restated in other words (found by shared six-word runs and by reading; after fix round 2)

- `SKILL.md` §"5. One phase at a time": sub-steps 1-12 summarise `references/phase-loop.md` §5.2 to §5.12, so commands and done tests appear in both.
- `SKILL.md` step entries 0-4 and 6-8 summarise the section of the same number in `references/start-steps.md` or `references/final-steps.md`.
- `SKILL.md` step 3 restates the other-CLI condition that `references/start-steps.md` step 3 states in full.
