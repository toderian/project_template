---
name: execute-plan
description: "Coordinate workers to execute an agreed task or approved plan, including single-phase tasks. Use when the user asks to implement a task ID, execute a task or plan file, or start or resume work already agreed in the conversation."
argument-hint: "Which task file, plan file, or approved plan should I execute?"
metadata:
  source: playbooks/skills/engineering/execute-plan.md
  pack: core
---

# Execute Plan

## Purpose

Execute an already-approved task or plan with phase discipline, per-phase commits, required checks and
independent review, at the smallest scale that still gives an independent verdict.

The requesting thread coordinates every execute-task invocation, including a one-line change, repair,
resume, parallel run or closeout. It briefs workers, dispatches independent reviewers, reconciles
their evidence, decides within the owner's grant and reports status. Pure questions can be answered directly.

Repository actions go to workers. The coordinator runs `at` itself, one plain command per call (no `;`, `|`, `&`,
`$`, backtick, `<`, `>`, parenthesis, backslash or newline; `2>&1` and a pipe into `head`, `tail`, `grep` or
`wc` are allowed), except `at lease run`, `at task run`, `at job run`
and `--check` on `at task phase`: they run a command the caller writes. It also runs `date`, reads its run
directory, and reads and writes its memory directory. `at pr ready`, `at lease take --serve` and
`at lease resources --health` run repository commands, so a worker runs them. Git, file reads and edits, tests and
commits stay with workers. An `implementer` edits and runs scoped checks. An `execution-worker` inspects the
checkout, prepares briefs and diffs, persists reports, runs checks, updates state and performs authorized
commits, integration and closeout, one bounded assignment and one writable checkout at a time. Reviewers return
their reports. Only the orchestrator dispatches another role. When an execution worker launches `at task run`,
the driver owns its stages and the parent never also dispatches them. Workers report actions with identity,
checkout, gate, evidence paths and outstanding conditions; a missing worker returns one blocker and the last
checkpoint. The parent never runs other repository tools as a fallback.

Resolve “execute this task”, “implement <TASK-ID>” and “go ahead” from the owner's request and the agreed
work in context. The first dispatch goes to an execution worker to locate the task, resolve the checkout and
prepare or reconcile the checkpoint. A request to explain or plan a task ends with the answer or plan.

Invoking this skill is consent to create commits for completed phases. Do not ask again before each
normal phase commit, but do protect unrelated local work. Downstream repos may squash the phase
commits after the task is complete and reviewed (`agents-core:squash-workspace-commits`).

Dispatch rules, status vocabulary, the report contract, the fix-loop cap and the `Ruling:` format come from
`agents-core:subagent-protocol`; this skill only says when to apply them. Commit messages follow
`agents-core:git-discipline`.

## Required outcome

- Every phase acceptance criterion is met and the required checks pass.
- Each completed phase has its own commit, made by the execution worker, and a `committed` row with its SHA in
  `_runs/<TASK-ID>/state.md`; each passed an independent review sized to the phase (step 5.6), or every open
  finding carries a `Ruling:` line.
- The final whole-task review reports no blocking or acceptance-failing findings; residual concerns are recorded
  as non-blocking. Every decision taken without the owner has a `Decision:` line in `state.md`.

## Run to the end

A run is finished when every row is `committed` and closeout is done, or every row left is `parked` or `blocked`,
across **all** accepted tasks. [references/run-to-end.md](references/run-to-end.md) has the detail.

- **Waiting.** After dispatch, wait for the workers in the open turn: one blocking wait, never a poll. At each phase
  handoff dispatch the next authorized worker before ending the turn.
- **How a turn may end.** Step 3 arms the run guard. From then on a turn may end mid-run only when the last message
  carries, on a line of its own, `Run: WAITING <live task or timer ID> <optional description>` or
  `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`; a Stop hook sends anything else back to the first open
  row. An out-of-turn `WAITING` requires a running job **and a verified way to wake this coordinator on this client**;
  without it, use the native wait in the open turn (a worker notification alone cannot collect its result). `BLOCKED`
  is for when no open row can proceed without the owner. A context limit ends on `Run: HANDOFF`; no limit is written
  as an owner block.
- **What `BLOCKED` accepts.** Every unsupervised armed run accepts only the `owner-only:` form, `<class>` a default
  class (`agents-core:unattended-run`, "Default decisions"; a supervised worker writes no class, see there). In place
  of `<class>: <item>` it also takes a whole item of the task's `Owner only:` line, or a tool item (`review cap` only
  once `state.md` carries a `Note: review cap reached:` line, `new gate` only at level `strict`).
- **Never a stop.** A merge is never a stop: `at pr merge`, and on a refusal stack the next work with
  `at pr stack <url>`. A `PARKED:` push is a parked row; a push the git rules allow is never a question or a stop.
  `Merge pending:` PRs never keep a closed-out run open.
- **Decisions.** Every run applies the decision classes of `agents-core:unattended-run` step 5: a decide-class item (a
  retry, a step existing evidence covers, a scope-preserving choice) you decide and log as a `Decision:` line; an
  owner-only item you park, and continue with what does not depend on it. An owner-started run reads level `decide`
  unless the owner set another, and applies that skill's "Default decisions". Reverting a change or undoing a commit
  needs authority for that action. Honor an explicit run-wide stop.
- **Owner questions.** Only an owner-only item reaches the owner, through `agents-core:ask` once, never as a bare
  sentence; under a supervisor through `at sup ask`. Batch every open question into one ask per wake. Until it is
  answered, every later progress or status message keeps `Needs you: <the question, one line>` just above its `Run:`
  line, never asking it again; the Stop hook notifies the owner. While unblocked guarded work is open, the PreToolUse
  hook refuses `AskUserQuestion` in any armed run: park the question (`Note: parked: owner-only: …`, `Needs you:`
  above `Run:`) and continue. Self-rule (`Ruling:`) only a review cap or a fix-or-defer question; baseline
  acceptance, merges and evidence loss stay the owner's and parked. Ask only once nothing unblocked is left.
  When the owner delegated review decisions (step 3 logs their `Ruling:`): At the cap that ruling stands, and a push
  stamp still missing is a closeout line for the owner's push (`Push: no stamp: <gate, reason>`), never a mid-run
  question; only a `[C]` inside an acceptance criterion stops the run.

## Process

Read a step's reference when the step starts, and `references/run-to-end.md` at step 3, whether or not the guard
arms. A reference does not come back after a compaction: read again the current step's reference and, while the run
is unfinished, `run-to-end.md`.

### 0. Pick the rung

Choose serial or parallel waves, the rung and the review tier, and find the dispatch surface:
[references/start-steps.md](references/start-steps.md) §"0. Pick the rung". Done: the wave plan is printed and
the rung is chosen; `state.md` gets `mode:` and `mode_reason:` in step 3. `mode:` is `small`, `normal` or `risky`:
"large mode" is `risky`, "small mode" covers `small` and `normal`. A tier never waives a review the policy requires.

### 1. Resolve and normalize the input

Read the task or plan and detect a resumed run:
[references/start-steps.md](references/start-steps.md) §"1. Resolve and normalize the input". Done: a durable plan
file holds phases, acceptance criteria and checks. If phases, acceptance criteria, or checks are missing, normalize
the plan before implementation: a change of scope or a product decision needs the user's approval; a clarification of
execution mechanics is recorded in the execution log.

### 2. Resolve repo scope, branch policy and autonomy

Record them per repo:
[references/start-steps.md](references/start-steps.md) §"2. Resolve repo scope, branch policy and autonomy". Done:
`work_mode` and `autonomy` are recorded. No level authorizes a merge outside `at pr merge`, a release or a deploy;
merges go only through `at pr merge <PR-URL> --task <ID>`, and a refused code PR is stacked on, never a stop.

### 3. Protect the worktree and open the run

Guard unrelated changes, open the run state and arm the coordinator:
[references/start-steps.md](references/start-steps.md) §"3. Protect the worktree and open the run". Done:
`state.md` exists with the base revision, and the run guard is armed or the reason it cannot be is recorded. Unrelated
dirty changes inside files the phase must edit: run `at sessions` and ask the live sessions first
(`agents-core:subagent-protocol` references/other-sessions.md); when none claims them, stop and ask the owner. Never use destructive cleanup. `at run-guard disarm` is
the owner's. Another CLI implements only when the owner asked for it, in their words.

### 4. Architecture review (large mode only)

A read-only critic checks the plan before code:
[references/start-steps.md](references/start-steps.md) §"4. Architecture review (large mode only)". Done: the
verdict is `PROCEED`, or every required plan change is applied or reconciled. Small mode skips the step.

### 5. One phase at a time

Continue at the first uncommitted phase. Four commands do the mechanics of steps 2 to 11:
`at task phase start|package|verdicts|commit <TASK-ID> N`. Each writes its prompt files
([references/briefs.md](references/briefs.md)), updates state itself, prints at most 8 lines and a digest line,
and refuses with exit 3 and one line on stderr. `--check CMD` is the worker's: you omit it and the checks come
from the phase's `Checks:` line. Without `agents-tasks`, do the steps by hand.
Past the context budget (~150k tokens; ~170k for the armed coordinator) do not start another phase: finish the
current one and end on `Run: HANDOFF` ([references/context-budget.md](references/context-budget.md)).
One plan per coordinator session: after closeout end the run normally and start the next plan in a fresh session
(a compaction restarts at 70k to 88k, a fresh session at about 55k); `Run: HANDOFF` is for a reached budget only.

Each sub-step below is its command and done test. The rules of 2, 4 to 10 and 12 are in
[references/phase-loop.md](references/phase-loop.md) under the same number: read it when step 5 starts.

1. **Gate.** `git status --short`. Under a supervisor, read `at sup inbox --task <TASK-ID>`: a context budget
   note means hand off instead of starting the phase, a token budget note means park. Done: tree and inbox read.
2. **Brief.** `at task phase start <TASK-ID> N [--fence PATH]... [--note TEXT]...`. Done: baseline checks pass or
   the owner ruled, and `phase-N/brief.md` and `prompt-implementer.md` exist.
3. **Mark.** `start` also sets the row `implementing`, `Attempt` +1, and records `Phase N: BASE`.
4. **Implement.** One scoped `implementer`, or the peer when `state.md` says `implementer:`
   (`at peer run --role implementer --state <state.md> --phase N`). Done: it reports the phase implemented.
5. **Package.** `at task phase package <TASK-ID> N`, then in **one message** every reviewer the gate requires and the
   peer where the policy requires it.
   Done: the row is `reviewing` and no commit happens until every required reply is in.
6. **Review.** Read-only reviewers sized to the phase, then `at task phase verdicts <TASK-ID> N`. Done: every report exists and the
   row holds the verdicts.
7. **Fix loop.** `at task phase package <TASK-ID> N --fix R`, re-review, `verdicts` again. One fix round fixes all
   findings; default two rounds. Done: no verdict is `FAIL` and no blocking finding is open, or the cap is reached.
8. **Adjudicate at the cap.** Only at a cap or ceiling: file follow-ups, write a `Ruling:` per still-open finding in
   `state.md` and continue; park an item only when it is owner-only. Three things you never rule away: a finding whose
   acceptance loses data or evidence (the owner's ruling in chat), a remaining required failure (stays blocking) and
   a structural-round block. If every path forward is a guess, row → `blocked`, preserve the failing input, worktree
   and smallest decision needed. Park the item and go on with the work that does not depend on it. Done: each finding
   has its line, or the row is `blocked`.
9. **Verify and record.** The worker runs the scoped checks through `at task phase commit`; a failing case runs
   first after a repair, and long jobs get a `Schedule:` line. Done: `checks.log` holds passing output for the reviewed tree.
10. **Commit.** `at task phase commit <TASK-ID> N --type T --summary TEXT [--why TEXT]`. Done: the row is
    `committed` with its SHA; never commit over a failing required test, unmet criterion or unruled finding.
11. **Close the row.** `commit` does it, then runs `at ledger check` and `at task run-state check <TASK-ID>`; by
    hand: `at task run-state set <TASK-ID> --phase N --status committed --commit <sha>`, then both checks.
12. **Re-validate the remaining plan.** After a row closes, after a scope change and before any `Cost: high` step.
    Done: every step to drop has a `Decision: drop` line, and a scope change also re-baselined the code.

### 6. Final validation

Re-validate (step 5.12, [references/phase-loop.md](references/phase-loop.md)), size the change and start the whole
final round in one message:
[references/final-steps.md](references/final-steps.md) §"6. Final validation". Done: every check, seat, validator
and review of the round has returned.

### 7. Final whole-task review

Independent reviewers and the peer read the whole range:
[references/final-steps.md](references/final-steps.md) §"7. Final whole-task review". Done: all `PASS` with no
blocking finding and `at task run-state check <TASK-ID> --final` passes. Only a failed check, a `(diff)` critical
finding or an unmet criterion starts the bounded final repair; an unavailable reviewer or peer is a capability
blocker and consumes no repair.

### 8. Close out the task

Close the task, make the PRs ready and report once:
[references/final-steps.md](references/final-steps.md) §"8. Close out the task". Done: the closeout worker returned
success, every PR the task needs is open, and the report lists them. Pushing the branches and opening the PRs is never
a question at L3.

## Other references

- [rungs.md](references/rungs.md): rungs, large triggers, review tiers (step 0).
- [repo-scope.md](references/repo-scope.md): work mode, branches, autonomy, several repos (steps 2, 8).
- [run-state.md](references/run-state.md): `state.md` format, run guard, resume, plans without `agents-tasks`.
- [watch-and-heartbeat.md](references/watch-and-heartbeat.md): `Watch: on` runs (step 3).
- [runtime-claude.md](references/runtime-claude.md), [runtime-codex.md](references/runtime-codex.md): dispatch on this
  harness; [inline-execution.md](references/inline-execution.md) when it cannot dispatch.
- [scripted-driver.md](references/scripted-driver.md): `at task run`, repair ceilings.
- [review-gates.md](references/review-gates.md): review decision, repairs, fan-out, final peer (steps 5 to 7).
- [revalidate.md](references/revalidate.md): step 5.12.

## Limits

- **One checkout per run.** A task whose `Repos` metadata spans repos is one run per repo, in the order the
  phases require. Phases run in order here, so `Interface:` lines are always complete; independent phases or
  child tasks run as waves under `agents-core:execute-parallel`.
- **Implementers execute what they read.** An implementer with edit and Bash approval acts on repository content,
  including anything injected into it; the plugin hooks gate dangerous git, shell and secret paths, nothing else.
  For an untrusted repository use the worktree isolation in [references/runtime-claude.md](references/runtime-claude.md)
  and review the diff package first.

## Quality bar

- The plan/task is the source of truth for scope, `_runs/<TASK-ID>/state.md` for resume; your context holds
  paths and verdicts, not report bodies, diffs or test logs.
- Each phase is independently reviewable from its commit and `phase-N/` directory, with every required check's
  command, actor and result recorded; required review has independent evidence and every unfixed finding a
  `Ruling:` line; unrelated work stays unstaged, and a squashed commit keeps the phase/review summary.
  Size is measured at every review point; unexplained growth is itself a finding.
