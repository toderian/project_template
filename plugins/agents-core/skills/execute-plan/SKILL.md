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
across **all** accepted tasks. After dispatch, wait for the workers in the open turn: one blocking wait, never a
poll ([references/context-budget.md](references/context-budget.md) §"Waiting and status reads"). Match results to their gates, have the
execution worker checkpoint the evidence, and collect every terminal result before final closeout. At
each phase handoff dispatch the next authorized worker before ending the turn. If the owner defers one item, park
it and its dependants and continue independent work. Reverting a change or undoing a commit needs authority for
that action. Honor an explicit run-wide stop.

- Step 3 arms the run guard. From then on a turn may end mid-run only when the last message carries, on a line
  of its own, `Run: WAITING <live task or timer ID> <optional description>` or
  `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`; a Stop hook sends anything else back to the first open row.
  The description of a `WAITING` names what runs, what starts next and an ETA (`phase 3 review; then commit;
  ~6 min`), so the owner never has to ask for status. An out-of-turn `WAITING` requires a running job **and a verified way to wake this coordinator on this
  client**; without it, use the native wait in the open turn (a worker notification alone cannot collect its
  result). `BLOCKED` is for when no open row can proceed without the owner. Every unsupervised armed run accepts
  only this form, `<class>` a default class (`agents-core:unattended-run`,
  "Default decisions"; a supervised worker writes no class, see there). In place of `<class>: <item>` it also takes a whole item of the task's `Owner only:`
  line, or a tool item (`review cap` only once
  `state.md` carries a `Note: review cap reached:` line, `new gate` only at level `strict`). A merge is never a
  stop: `at pr merge`, and on a refusal stack the next work with `at pr stack <url>`. A `PARKED:` push is a
  parked row; a push the git rules allow is never a question or a stop. A context limit ends on `Run: HANDOFF`;
  no limit is written as an owner block. `Merge pending:` PRs never keep a closed-out run open.
- Every run applies the decision classes of `agents-core:unattended-run` step 5: a decide-class item (a retry,
  a step existing evidence covers, a scope-preserving choice) you decide and log as
  a `Decision:` line; an owner-only item you park, and continue with what does not depend on it. An owner-started
  run reads level `decide` unless the owner set another, and applies that skill's "Default decisions".
- Only an owner-only item reaches the owner, through `agents-core:ask` once, never as a bare sentence; under a
  supervisor through `at sup ask`. Batch every open question into one ask per wake. Until it is answered, every
  later progress or status message keeps `Needs you: <the question, one line>` just above its `Run:` line, never
  asking it again; the Stop hook notifies the owner. While unblocked guarded work is open, the PreToolUse hook refuses `AskUserQuestion` in any armed run: park the question (`Note: parked: owner-only: …`, `Needs you:` above `Run:`) and continue; self-rule (`Ruling:`) only a review cap or a fix-or-defer question; baseline acceptance, merges and evidence loss stay the owner's and parked. Ask only once nothing unblocked is left. Unblocked means a row that is implementing, reviewing or fixing, or pending with no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask.
- Answer a status question with a progress update in the open turn: per accepted task its latest verified
  result, active worker or next action, and concrete blocker if any. Resume dispatch or waiting immediately.
  `at task status` reads checkpoints without a model turn.

## Process

### 0. Pick the rung

At the start and on every resume of a multi-part task, run `at task waves <TASK-ID>` (by hand without
`agents-tasks`: `agents-tasks:task-ledger` references/todo-convention.md §"Planning parallel work") and print its
wave plan. A wave with two or more units selects the parallel rung without asking, unless the owner asked for
serial. Write the wave note (`agents-core:execute-parallel` step 1) even for one-unit waves, name the running
lanes in each status, and give a driver run `--lanes 3`. `at task run --lanes N --check <cmd>` still runs its check before every phase
commit and runs the lanes wave by wave. Start every ready unit at once up to the lane limit, and
refill a free slot when `at task waves <TASK-ID> --done <units> --running <units>` lists a unit whose dependencies
cleared, without waiting for the wave to end. Dispatching one unit while another ready unit sits idle needs a
`Decision: sequential — <reason>` line.

Choose the rung and review tier with [references/rungs.md](references/rungs.md): trivial, **small**, **large**
(tier `risky`, any large trigger), parallel (`agents-core:execute-parallel`) or program (`agents-tasks:wayfinder`).
Record `mode:` and `mode_reason:` in `state.md` when you open it (step 3); a run never de-escalates. "Large mode"
below is `risky`; "small mode" covers `small` and `normal`. A tier never waives a review the policy requires.

Detect the dispatch surface before requesting any repository action: [Claude](references/runtime-claude.md) or
[Codex](references/runtime-codex.md); if this session cannot dispatch, follow
[Unavailable dispatch](references/inline-execution.md). A worker may launch
`at task run <TASK-ID> [--mode small|normal|risky|auto]` as the delegated driver
([references/scripted-driver.md](references/scripted-driver.md)). A pasted plan or `docs/_plans/` file without
`agents-tasks` uses the same loop with hand-written briefs and state
([references/run-state.md](references/run-state.md) §"Without agents-tasks"). The execution worker resolves the
review decision before the first review dispatch and reserves each native repair before it
([references/review-gates.md](references/review-gates.md)).

### 1. Resolve and normalize the input

Read the task or plan file: phases, phase-level and whole-plan acceptance criteria, task-local `### Specification`
/ `### Design` and `Spec refs`, required checks (related tests, any explicit e2e requirement), expected files and
behavior, and where progress is recorded.

**Resume check.** If `docs/tasks_manager/_runs/<TASK-ID>/state.md` exists, this is a resumed run: follow
[references/run-state.md](references/run-state.md) §"Resume". Never re-run a committed phase; never rebuild the
state file from chat memory.

Progress goes in the task's `## Execution log` and phase checklists (a `docs/_plans` file gets ticked checkboxes
and a lightweight log); a pasted plan is first written to a durable plan/task file. If phases, acceptance
criteria, or checks are missing, normalize the plan before implementation: a change of scope or a product
decision needs the user's approval; a clarification of execution mechanics is recorded in the execution log.
Rewording an activity criterion ("run the soak test") as the outcome it proves, with a `Decision: drop` line for
the step, is not a scope change. Resolve the spec sources in the order of `agents-tasks:task-ledger`
references/spec-lifecycle.md and record each source and its status in one execution-log line; only
`implemented` backed by code, tests or task history counts as evidence.

### 2. Resolve repo scope, branch policy and autonomy

Single repo on its default branch with no `Repos` row: record `work_mode: default-branch`, `autonomy: L3`
(lower only as the task's `Autonomy`, the repo's `Autonomy max` or the owner's words set) and move on. Otherwise resolve each repo's work mode, branch and effective
autonomy as in [references/repo-scope.md](references/repo-scope.md). The git rules decide each push at L2 and above. No level authorizes a merge outside `at pr merge`, a release or a deploy;
merges go only through `at pr merge <PR-URL> --task <ID>`, and a refused code PR is stacked on, never a stop.

### 3. Protect the worktree and open the run

1. `git status --short`. Unrelated dirty changes outside the phase scope stay untouched (stage with explicit
   pathspecs); inside files the phase must edit: stop and ask. Never use destructive cleanup. Record the base
   revision (`git rev-parse --short HEAD`) in the execution log.
2. Open the run state (skip on a resumed run), then add `mode:` and `mode_reason:` to its frontmatter (later row updates: `at task run-state set`, not by hand):

   ```bash
   at task run-state init <TASK-ID> --base <rev> --branch <branch> --work-mode <mode> --autonomy <L?> --runtime <claude|codex>
   ```

   Add `--code-repo <path>` when the code diff lives in another checkout than the one holding `_runs/` (the
   task's `Repos` row, paths in `.local/repos.map`); `--branch` is then the code checkout's branch. Only when
   the owner asked, in their words, for the other CLI to implement this run, add `implementer: <codex|claude>`
   and a `Decision:` line quoting them (`agents-core:subagent-protocol` references/peer-check.md §"Peer
   implementer"); a provider request limited to one assignment keeps its scope in that brief.
3. Arm the coordinator on start or resume, yourself or through the first execution worker:
   `at run-guard arm --coordinator <TASK-ID|state.md>...`, naming every task in the authorized chain, or the
   run-state path for a plan without a task ledger. Confirm the marker belongs to the requesting session. If the
   identity or hook is unavailable, record that and use the in-turn wait. The guard ends itself when the tasks
   are archived; `at run-guard disarm` is the owner's. When the task's `### Unattended run` section says
   `Watch: on`, arm with the watchdog instead, and for an `unattended` task where the harness has a scheduler
   schedule the heartbeat, cancelled at closeout ([references/watch-and-heartbeat.md](references/watch-and-heartbeat.md)).
4. When the run ends in a release or another gated command, run its dry run or gate check before the first dispatch.
5. When the owner delegated review decisions (the prompt, the grant or an `Authorised:` line says so), log one
   `Ruling:` before the first dispatch: the effective fix cap of each gate and what happens at it (file the open
   findings as follow-ups, `at peer cap`, continue). At the cap that ruling stands, and a push stamp still missing
   is a closeout line for the owner's push (`Push: no stamp: <gate, reason>`), never a mid-run question; only a
   `[C]` inside an acceptance criterion stops the run. A chain parent has no state.md of its own:
   `at task status <PARENT>` reports the armed chain and the parent's last Execution-log line.

### 4. Architecture review (large mode only)

Dispatch a read-only `plan-critic` on the strongest model with the brief in
[references/briefs.md](references/briefs.md) §"Architecture review"; in parallel the same brief goes to
`at peer run --role plan-critic` → `architecture-review-peer.md`, per `agents-core:subagent-protocol` §"Peer
check". `BLOCKED`: stop and ask the user or fix the plan. `REVISE`: update the plan and execution log, rerun or
explicitly reconcile, then proceed within the stable plan's remaining critique allowance. It satisfies the task
convention's plan-freshness review when it covers freshness and applicability. Small mode skips this step.

### 5. One phase at a time

Continue at the first uncommitted phase. Four commands do the mechanics of steps 2 to 11:
`at task phase start|package|verdicts|commit <TASK-ID> N`. Each writes its prompt files
([references/briefs.md](references/briefs.md)), updates state itself, prints at most 8 lines and a digest line,
and refuses with exit 3 and one line on stderr. `--check CMD` is the worker's: you omit it and the checks come
from the phase's `Checks:` line. Without `agents-tasks`, do the steps by hand.
Past the context budget (~150k tokens; ~110k for the armed coordinator) do not start another phase: finish the
current one and end on `Run: HANDOFF` ([references/context-budget.md](references/context-budget.md)).
One plan per coordinator session: after closeout end the run normally and start the next plan in a fresh session
(a compaction restarts at 70k to 88k, a fresh session at about 55k); `Run: HANDOFF` is for a reached budget only.

1. **Gate.** `git status --short`. Under a supervisor, read `at sup inbox --task <TASK-ID>`: a context budget
   note means hand off instead of starting the phase, a token budget note means park.
2. **Brief.** `at task phase start <TASK-ID> N [--fence PATH]... [--note TEXT]...` runs the dirty-tree and
   baseline checks (a failing required baseline stops the phase and its output stays in `state.md`; only the
   owner's quoted `Ruling:` accepts it as a baseline) and writes `phase-N/brief.md` plus `prompt-implementer.md`. Pass the **scope fence** with
   `--fence` and any step-1 clarification, or the lines of briefs.md §"Notes for the implementer", with
   `--note`; `Interface:` and `Ruling:` lines come from `state.md`. Implement only that phase; if the brief would
   need a later phase's work, update the plan first.
3. **Mark.** `start` also sets the row `implementing`, `Attempt` +1, and records `Phase N: BASE`.
4. **Implement.** Dispatch one scoped `implementer` (resume per `agents-core:dispatch-first`) with a one-line prompt naming `prompt-implementer.md`. On
   `NEEDS_CONTEXT` answer in a new `--note` and send it to the phase's implementer thread when one is live, else re-dispatch; on `BLOCKED` triage per
   `agents-core:subagent-protocol`; never re-dispatch an identical prompt. With `implementer:` in `state.md` the
   peer implements instead (`at peer run --role implementer --state <state.md> --phase N` → `phase-N/report.md`,
   fix rounds append a `## Fix round R` section) and you do not edit code yourself. Never start `codex exec` or `claude -p` by
   hand for any role.
5. **Package.** `at task phase package <TASK-ID> N` stages the tree, writes `diff.patch` (git-ignored,
   regenerable), `size.md` (`Flagged:` marks growth that needs a reason) and one prompt file per review the
   policy requires, and sets the row to `reviewing`. An implementer that changed nothing is reviewed against the
   run's diff since `base_rev`. By hand: `git diff <BASE> -- <scope fence>` into `diff.patch`, then
   `at task size <TASK-ID> --phase N --patch`.
   **Start the gate in one message.** When the implementer returns, freeze the tip, then start in **one message**
   every reviewer the gate requires (step 6) and the peer where the policy requires it. No commit until every
   required reply is in. The same fan-out as step 6's final round
   ([references/review-gates.md](references/review-gates.md) §"Fan-out round"), without its seats. The scoped
   checks are not part of it: `at task phase commit` runs them once, on the reviewed tree. A reviewer that does
   not reply is dispatched once more, with the same `Report:` path (it is still free); if it still does not reply, that gate is parked (the row is `blocked` for
   that gate), the other lanes go on, and no repair opens on partial reports: `at task phase verdicts` needs
   every report. No packaging or execution worker reruns tests the implementer just ran.
6. **Review**, read-only. A reviewer's reply *is* the report: dispatch with a one-line prompt naming its
   `prompt-reviewer*.md` file and a `Report: <path>` line with the path `package` printed under "reports go to"; the
   stop hook saves the reply
   (contract: `agents-core:subagent-protocol`). Dispatch every report-producing agent in the background where the
   harness allows. Check the file exists and keep only the verdict block in mind; open it only to adjudicate a
   finding. A missing file: [references/runtime-claude.md](references/runtime-claude.md) §"Failure handling". A
   peer run's report is its `--out` file; point at it, never copy it. The hook never overwrites a file: use a distinct
   receipt and report path for an authorized changed dispatch. The spec judgement is the **phase checklist**; task-wide criteria are
   verified once in steps 6–7, so a reviewer that fails a phase for a later phase's criterion is answered with
   that, not with a fix round. Size the review to the phase
   ([references/review-gates.md](references/review-gates.md) §"Size the phase review").

   Then `at task phase verdicts <TASK-ID> N` reads the reports, fills the row (`Spec`, `Quality`, `Security`,
   open count) and records each `Verdict`. While a verdict is `FAIL` or a blocking finding is open (`(diff)`
   origin only, `agents-core:subagent-protocol` §"Fix loop") it reserves the repair against its gate, writes
   `findings-R.md` and the fix prompt, and sets the row `fixing`. Other findings go to `phase-N/followups.md`.
7. **Fix loop**, effective gate cap, default two rounds. The execution worker snapshots the pre-fix worktree
   and merges the findings of every reviewer and the peer by **site** (file and line), never by class; each
   distinct failing input stays in the list. **One fix round fixes them all.** Hand `findings-R.md` to the scoped
   implementer with the fix prompt; then `at task phase package <TASK-ID> N --fix R` writes `size-fix-R.md` and
   the re-review prompt. Add `Note: Phase N fix R: code net +N (<files>)`. One re-review, Claude and the peer in parallel,
   reads only `findings-R.md`, the fix diff and that size file (`re-review-R.md`; a security finding goes to the
   `security-auditor` → `re-review-R-security.md`). Reopen another perspective when the repair changes its
   boundary. Admit only newly demonstrated critical regressions or unmet criteria; record each disposition; then
   run `verdicts` again. **Structural-round rule** (when a third round runs): when rounds 1 and 2 each grew the same code file, round 3
   uses the structural prompt (briefs.md §"Fix prompts") on the strongest model; if it still grows the file, row
   → `blocked` with a note naming the shape problem, ask nothing, and go on with independent work; never
   adjudicate it away with a `Ruling:`.
8. **Adjudicate at the cap.** At a cap or ceiling the run records a `Ruling:`, files follow-ups and continues; it parks an item only when it is owner-only.
   Rounds past the cap (two by default) exist only under `at task run`, at level `decide` or `full`, while the
   blocking count reached a new minimum within the last two, up to the repair ceiling; a run you coordinate
   yourself adjudicates at the cap (ceiling default: cap plus two;
   [references/scripted-driver.md](references/scripted-driver.md) §"Scripted resume and objective budgets").
   Then file each still-open finding as a follow-up (`phase-N/followups.md`; closeout turns them into tasks),
   record a `Ruling:` line for each in `state.md` through the execution worker, and continue.
   A remaining required failure stays blocking. A finding whose acceptance loses data or evidence needs
   the owner's ruling in chat (`agents-core:subagent-protocol` §"Fix loop"), not yours. If every path forward is
   a guess, row → `blocked`, preserve the failing input, worktree and smallest decision needed. Park the item and
   go on with the work that does not depend on it. Escalating mode retains the consumed allowance.
9. **Verify and record.** After a repair, run the failing case first. The execution worker then runs the
   phase's scoped checks (its `Checks:` line) through `at task phase commit`, which records the output in
   `checks.log`; they run once, on the reviewed tree. A phase commits on scoped checks: the full
   suite runs once per task, in step 6's final round, unless the phase carries a `Suite: required` line, which
   adds it before that commit. When the peer asks for a check, the execution worker runs it. The implementer returns any command over two minutes to
   the execution worker. Before a batch of jobs over ~5 minutes each, list each job and the resource it holds, run
   those that share none concurrently up to each resource's limit, write `Schedule: <steps, wall time each, total>` to `state.md`, tell the
   owner the total, and re-estimate when a step runs 30% over. Jobs, waits and leases:
   [references/context-budget.md](references/context-budget.md) §"Waiting and status reads". Record any interface
   later phases depend on: `at task run-state set <TASK-ID> --phase N --line 'Interface: …'`.
10. **Commit.** `at task phase commit <TASK-ID> N --type T --summary TEXT [--why TEXT]` (the worker adds
    `--check CMD`) runs the checks to `checks.log`, ticks the phase, appends the execution-log entry (what
    changed, verdicts, rulings, the `Total:`/`Flagged:` lines of `size.md`), syncs the ledger, stages the scoped
    files, task or plan and run directory with explicit pathspecs, commits in the format of
    `agents-core:git-discipline` and sets the row `committed` with its SHA. It refuses when the tree changed since
    the last review. Failing commit hooks are fixed and the checks rerun; never commit a phase with failing
    required tests, unmet criteria, an unruled open finding, or a task file that does not reflect it.
11. **Close the row.** `commit` does it, then runs `at ledger check` and `at task run-state check <TASK-ID>`; by
    hand: `at task run-state set <TASK-ID> --phase N --status committed --commit <sha>`, then both checks.
12. **Re-validate the remaining plan.** After a row closes, after a scope change, and before any `Cost: high`
    step: drop each remaining step that existing evidence covers or whose `Needed-if:` is false, with a
    `Decision: drop` line, as in [references/revalidate.md](references/revalidate.md).
    **A scope change re-baselines the code, in the same turn as the plan.** When the owner narrows or replaces
    the design, dispatch a worker to list every file the branch adds or changes against the new scope
    (`git diff --stat <base_rev>`): `keep` or `drop` per file, logged as `Decision:` lines. Dropped code leaves
    the branch before any further phase starts: copy the tip to a local `park/<TASK-ID>` branch, then delete the
    dropped files, their tests and their fixtures in one commit. `at check --skip-commands` in the code checkout
    shows what nothing uses any more. Rewriting only the plan leaves the old design's code on the branch, where
    every later review reads it as intended.

### 6. Final validation

Run step 5.12 first. Run `at task size <TASK-ID> --final --patch` → `_runs/<TASK-ID>/size.md` and
`final/diff.patch`, log its `Total:` and `Flagged:` lines (`at task log <TASK-ID> TEXT`), and at code net ≥ 600 or
≥ 15 files add `Note: PR size <…>; split candidate: <yes|no, why>` to `state.md`.

Then start the whole final round in **one message**; no part of it waits for another:

- an `execution-worker` that starts each of these as its own background job (`at job run --name <name> --
  <command>`) and returns the job names: the final required checks (e2e only here unless a phase required it
  earlier; record why when e2e is `N/A`, and do not invent a harness the plan did not ask for), the peer review
  of step 7, and the focus seats of [references/review-gates.md](references/review-gates.md) §"Fan-out round";
- `spec-validator` over **all** acceptance criteria (`_runs/<TASK-ID>/validation.md`) wherever public behavior can
  be run: it is blind to the implementation and runs fault-injection probes, also on behavior the change relies
  on but did not touch, which is where a read-only review cannot look. Record `n/a: <why>` when nothing can be
  run. A required blind gate needs a fresh validator with verified isolation;
- the unanchored `reviewer` of step 7.

Jobs that share a one-at-a-time resource take it with `at lease run` (step 5.9). Wait once per lane
([references/context-budget.md](references/context-budget.md) §"Waiting and status reads"): `at job wait <name>`
for a job, one blocking wait for a subagent, never `sleep N; cat`. Failed checks and findings go to the final
repair below.

### 7. Final whole-task review

The execution worker packages the complete final range, including any pending reviewed changes, in
`final/diff.patch` for file-only reviewers. Per-phase reviews saw one diff each; this looks at the whole,
read-only, unseen by each other. Apply the effective policy and recorded evidence first. The default large final
uses:

- one **unanchored** `reviewer` (`Stage: both`, briefs.md §"Final review 2, unanchored") → `final-review-2.md`: only
  the goal sentence, the diff range and the consequence checklist, no plan, design, `Ruling:` lines or state, so
  it cannot conform to a decision that was wrong;
- the peer, once, on the whole pushed range, with the brief `at peer brief` writes (briefs.md §"Final prompts")
  through `at peer run --role reviewer` → `final-review-peer.md`, per `agents-core:subagent-protocol` §"Peer check"; its confirmed findings count like a
  reviewer's. With no peer enabled, a `reviewer` on that prompt with the simplicity judgement folded in replaces
  it → `final-review-1.md`.

Both start in the step 6 message. A code diff that spans two or more path areas also gets the fan-out round of
[references/review-gates.md](references/review-gates.md) §"Fan-out round": 2-3 focus seats beside them, one
frozen findings list from every lane, one final repair, one peer re-run. A docs-only or single-area diff skips
the seats; the rest of this step is unchanged.

A separate simplicity pass (`Stage: simplicity` → `final-review-simplicity.md`) or an architecture pass runs only
when the task or plan asks for it. **Every rung that ends with code commits** (small mode too) gets the peer, run
with cwd = the checkout that holds the code diff; exit 3 on a `required` checkout parks that push
([references/review-gates.md](references/review-gates.md) §"Final peer"). Before closeout run
`at task run-state check <TASK-ID> --final`.

- All `PASS` with no blocking finding: `at task tick <TASK-ID> --acceptance`, record the result, proceed to
  closeout. Non-blocking findings go to `final/followups.md`; closeout files them.
- A failed check, `(diff)` critical finding or unmet criterion starts the bounded final repair in
  [references/review-gates.md](references/review-gates.md) §"Final repair": the repair stays uncommitted through
  independent re-review and is committed only after checks and review pass for the current inputs. An
  unavailable reviewer or peer is a capability blocker and consumes no repair.

### 8. Close out the task

After the final review passes, delegate verified tracked-task closeout to the execution worker using
`agents-tasks:complete-task`, without waiting for a separate closure request. Close only when the whole task
scope is complete, including other repositories; continue an authorized task chain after closeout succeeds, else
report the blocker and keep dependent tasks waiting. Wait in-turn for the closeout worker's terminal result even
after its last write (a committed row can make the Stop hook report `DONE` early), then answer the owner from it. The armed gate denies `Write` and `Edit` outside the memory directory.
On failure, reconcile the writes before retrying.

**Every repo, one report.** "Finalize it" and "open the PRs" cover each repo the change reaches, the UI included
([references/repo-scope.md](references/repo-scope.md) item 3). Report the work as ready only when every one of those PRs is open, and
list them together in merge order. If the owner needs one early, name the PRs still missing in the same message.
Pushing the branches and opening the PRs is never a question at L3.

**Ready for review.** Before the run says a PR is ready, a worker runs `at pr ready --task <ID>` from the
checkout that holds the run state, with `--repo <code checkout>` in a split run (`agents-core:git-discipline`;
`--dry-run` shows the steps). With no `ship` list or no run state, it does the ship checklist by hand, then
`git push -u origin <branch>` and `gh pr create`. For a UI change, first serve the
`preview:` line of `AGENTS.md` Commands when it is filled: a worker runs
`at lease take <resource> --for <TASK-ID> --serve` when the resource declares `serve`; else it takes the lease
without `--serve` (`--ttl <minutes>` for an entry with no `kind`) and runs the `preview:` command itself. It
checks a declared `health` with `at lease resources --health` and reports the URL, without asking
([references/context-budget.md](references/context-budget.md) §"Waiting and status reads").

**Stacked work** learns of a merge with `at pr status --task <ID> --wait <seconds, at most 3600>`: exit 0 all
merged; 3 at the timeout (`pending` lines), and at once for a PR closed unmerged, a `gh` failure or no recorded
PR. Wait only when open work needs the merge; a pending merge never holds a closed-out run.

Merges at closeout: open the hub PR when the hub branch is not the default one, record it as `PR: <url>` and run
`at pr merge` on it in the same step (it waits up to 10 min for pending checks); on a refusal fix it and retry
once, then park it with a `Note:`. Never ask about a hub PR. List the code PRs still `Merge pending:`
(`at pr status`) in the closeout report and the final notification ("N merges wait for you: <urls>"); write
`Awaiting merge: <url> …` in the task's Execution log and keep the task in `_todos/` as `in_progress`, so the run
guard ends the run.

A standalone plan closes with the plan receipt ([references/run-state.md](references/run-state.md) §"Without
agents-tasks"). Verify the final diff and commit scope before declaring closeout; report unresolved changes if
the grant precludes a required commit. Never squash early or remove run evidence before closeout consumes it;
`agents-core:squash-workspace-commits` is optional afterwards.

Before a release, commit every report written after the last commit (the release report, `final/release.md`) and
every file under `RUN/replies/`, as `docs: record the <X.Y.Z> release`, so the clean-tree check in `release.sh` passes.
No script writes these files.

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
