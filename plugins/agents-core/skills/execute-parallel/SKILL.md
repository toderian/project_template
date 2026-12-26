---
name: execute-parallel
description: "Execute a plan whose parts are independent as parallel lanes: each lane implements and reviews its phases in its own git worktree, lanes are merged one at a time with the lane's scoped checks run after each merge, and the integrated result gets its own review before the final one. Use when a task has phases marked with `After:` lines or `Execution: parallel`, when a parent task has two or more child tasks that do not block each other, or when the user asks to parallelize a task, run phases or children in parallel, or speed up a slow run."
argument-hint: "Which task, parent task or plan should run in parallel lanes?"
metadata:
  pack: core
---

# Execute Parallel

## Purpose

`agents-core:execute-plan` runs one phase at a time, so the wall-clock time of a plan is the sum of
its phases. When phases or child tasks do not depend on each other, run them at the same time and
pay only for the slowest. The price is integration: lanes were reviewed apart, so the merged result
is reviewed again as a whole.

The phase loop, briefs, reviews, fix loop, run state and commit rules are those of
`agents-core:execute-plan`. This skill decides only what runs together, where, and how it comes
back together.

Not for: a runtime without subagents (inline), or a plan with fewer than two units runnable at once.
Those go to `agents-core:execute-plan` as they are.

The requesting thread dispatches and reconciles. Assign each checkout operation below to its
execution worker. Implementers own scoped fixes and independent reviewers own verdicts. Only
one worker writes each checkout. The integration worker owns worktree creation, merges, tests
and evidence. A missing worker reports its last checkpoint and parks the affected lane.

## Process

### 1. Build the waves

A **unit** is a phase of one task, or a whole child task of a parent.

- Phase edges: the `After:` line under the phase heading (`After: none`, `After: 1, 2`). A phase
  without one depends on the phase before it. When a phase lacks `After:`, add the line to the task
  file before the waves (execution mechanics, logged as in `agents-core:execute-plan` step 1):
  `After: none` unless it needs an earlier phase's output to begin. `at task run` reads the same lines.
- Child-task edges: `Blocked by`, plus the order the parent states.
- Give each unit its scope fence (files and directories it may touch) from its checklist. A fence
  includes the generated files and seed copies its sources rebuild.

Compute the waves with `at task waves <TASK-ID>` (the parent's ID for children). Two units share a
**wave** when neither needs the other's output to begin and they do not need the same single-holder
resource (a lab or device lock, a port, a database, a migration number). Overlapping fences do not
split a wave: they order the **merge** (step 4), lowest phase or task first. Record that order as
`Note: merge order: phase 1 before phase 2 (both write <file>)`.

At most **3 lanes at once**: more lanes burn tokens in one burst and outrun your ability to
adjudicate reviews. **Start every ready unit at launch**, up to the cap and the lease limits, never one
wave at a time. A unit over the cap waits for a free slot, not for its wave to end. A child task with
several phases is one lane that runs its phases in order.

**Refill.** A slot is free when its lane is merged (step 4) or parked. Then run
`at task waves <TASK-ID> --done <merged units> --running <running units> --parked <parked units>` (units
`P2` or child ids; `none` for an empty list; without the command, compute the same by hand from the
`After:`/`Blocked by` lines). It prints `ready: P4, P5` or `ready: none`: units whose dependencies are all
merged and that have not started. A parked unit is never ready and its dependants stay blocked. The scripted
`at task run --lanes` driver does not refill: it still runs wave by wave. Start them in the free
slots at once, from the new integration commit; do not wait for the other lanes. A start waits only on a
data dependency, a single-holder resource or the cap.

Record the result in the run state before any dispatch, and announce it to the owner in the
same turn, without waiting for a reply: `Note: wave 1: lane A = phase 2; lane B = phase 3; lane C =
TASK-282`. Each refill adds `Note: refill: lane <x> = <unit> (after <deps>)`. Each later status names the
lanes running. If every wave has one lane, write
`Note: wave plan: serial (<reason>)`, then stop here and use `agents-core:execute-plan`. Dispatch
every ready unit in one turn (step 3); a unit held back while a lane is free needs a
`Decision: sequential — <reason>` line.

### 2. Open the run on the integration checkout

Run `agents-core:execute-plan` steps 1–4 (input, branch policy, worktree protection and run state,
architecture review) in the checkout and on the branch the work mode names: the **integration
checkout**. It alone holds the bookkeeping: task files, `docs/tasks_manager/_runs/`, ledgers. Lanes
never edit those, because every lane would conflict on the same state file and generated ledgers.

Done when each task in the wave has a run state and the guard is armed for all of them.

### 3. Run a wave

1. **Worktrees.** Per lane, from the integration branch's current commit (the wave base):

   ```bash
   git worktree add <worktrees dir>/<repo>-<TASK-ID>-lane-<x> -b <integration branch>-lane-<x>
   ```

   outside the checkout, where the repo keeps its worktrees. Lane branches are local and temporary;
   they are never pushed. Add `Note: lane <x>: <path>, branch <name>, base <sha>` to the run state.
2. **Dispatch all ready lanes in one turn**, in the background. Each implementer gets its brief by absolute
   path in the integration checkout's `_runs/<TASK-ID>/phase-N/`, writes its report there, and works
   only in its lane's worktree inside its scope fence. Model and effort as the runtime reference of
   `agents-core:execute-plan` says.
3. **Drive each lane as its own phase loop** as replies arrive: package the diff from the lane's
   base, review, fix loop, adjudicate, verify. Commit the code in the lane worktree with explicit
   pathspecs; record that SHA in the row. Keep the bookkeeping commits on the integration checkout.
   One lane waiting on a reviewer never holds another lane's next step.
4. **Refill on every merge.** When a lane merges (step 4) or parks, run the refill command and dispatch
   the units it lists into the free slots (steps 1-2 of this step, base = the new integration commit)
   before anything else. Never hold a free slot until the other lanes finish.
5. **Park, do not stall.** A lane that blocks is parked with its worktree kept; its dependants are
   parked with it; the other lanes go on.

Done when no unit is ready, no lane is running, and every row is `committed` or `parked`.

### 4. Integrate

In the integration checkout, one lane at a time as each finishes (several done together: lowest phase or
task id first, or the recorded merge order). A lane that finishes before a recorded merge-order predecessor
waits for that predecessor to merge; a parked predecessor voids the order, so the finished lane merges at once
and the parked lane resolves the overlap when it resumes. When the integration checkout is on the default branch, run
`at sessions` before the first merge (`agents-core:subagent-protocol` references/other-sessions.md):

1. `git merge --no-ff <lane branch>`. A merge, not a rebase or squash: the SHAs in the run state stay
   valid.
2. On a conflict (expected for lanes whose fences overlap, merged in the recorded merge order): have
   the integration worker resolve it only when both sides are additive (two entries in a list or registry). Otherwise abort the merge and dispatch a fresh implementer in that lane to rebuild its
   change on the integration branch's current commit; its diff is reviewed again.
3. Run the scoped checks of the merged lane's phases after **each** merge, so a failure names its lane. Fix
   it in that lane's scope before the next merge. The full suite runs once, at closeout.
4. `Note: lane <x> merged at <sha>`.

Merging a lane never waits for the others. When no lane is running and nothing is ready, review the
integrated range: `git diff <first wave base>..HEAD` goes to two independent reviewers with the
question the lane reviews could not answer: do the lanes fit together? Interfaces one lane defines
and another uses, the same helper written twice, every conflict resolution, behaviour that only
exists once both are present. One fix wave, as at the final review of `agents-core:execute-plan`.
A refilled unit starts before this review and gets the `Interface:` lines recorded so far; a finding
that changes an interface goes to its lane as a fix.

Remove each merged lane (`git worktree remove`, `git branch -d`) as soon as it is merged.

### 5. Finish

Final validation, the whole-task review and closeout are `agents-core:execute-plan` steps 6–8, run
on the integration branch. Start the closeout work together in one message as step 6 says: tests, final
reviewers, spec-validator, and the closeout preparation that needs no verdict (ledger sync, evidence,
`agents-tasks:complete-task` draft). Only the commit and the status flip wait for the verdicts. For a parent task, each child closes out on its own, then the parent.

## Limits

- Lanes in different repositories are independent by construction: one integration checkout per
  repo, the 3-lane cap across all of them.
- Running lanes cost roughly their count in tokens at once. On a tight budget, lower the cap.
- A resource only one holder may use (a lab, a device) makes its units serial however the files fall.

## Quality bar

- Every unit started passed both start tests, the waves, refills and merge order are in the run state, and
  every unit held back from a free lane has a `Decision: sequential` line.
- No lane slot sat free while `at task waves --done` listed a ready unit.
- Bookkeeping exists only in the integration checkout; lane commits hold code only.
- The checks ran after each merge; the integrated diff of every wave was reviewed.
- No lane worktree or branch outlives its merge, except a parked lane's, which is noted.
