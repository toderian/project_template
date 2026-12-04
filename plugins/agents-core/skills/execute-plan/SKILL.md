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

Execute an already-approved task or implementation plan with phase discipline, per-phase commits,
required checks, and independent review before declaring the work satisfactory — at the smallest
scale that still gives an independent verdict.

The requesting thread coordinates every execute-task invocation, including a one-line change, repair,
resume, parallel run or closeout. It briefs workers, dispatches independent reviewers, reconciles
their evidence, decides within the owner's grant and reports status. Pure questions can be answered directly.

The steps below assign repository actions to workers, with one exception: the coordinator runs `at` itself,
one plain command per call (no `;`, `|`, `&`, `$`, backtick, `<`, `>`, parenthesis, backslash or newline).
Where a step has the execution worker run only an `at` command, you may run it, except `at lease run`,
`at task run` and `at job run`: they run a command the caller writes. Git, file reads and edits, tests and commits stay with workers. An `implementer` edits and runs scoped checks. An `execution-worker`
inspects the checkout, prepares briefs and diffs, persists reports, runs checks, updates state and performs
authorized commits, integration and closeout. Give it one bounded assignment and one writable checkout at a
time. Reviewers return their reports. Only the orchestrator dispatches another role. When an execution worker
launches `at task run`, the driver owns its stages through completion or a documented stop. The parent waits
for that worker and never also dispatches those stages. Workers report actions with their identity, checkout,
gate, evidence paths and outstanding conditions. A missing worker returns one blocker and the last
checkpoint. The parent never runs other repository tools as a fallback.

Resolve “execute this task”, “implement <TASK-ID>” and “go ahead” from the owner's request and
the agreed work in context. The first dispatch goes to an execution worker to locate the task,
resolve the checkout and prepare or reconcile the checkpoint. A request to explain or plan a
task ends with the requested answer or plan. A pasted implementation plan needs explicit phases,
acceptance criteria and checks.

Invoking this skill is consent to create commits for completed phases. Do not ask again before each
normal phase commit, but do protect unrelated local work. Downstream repos may squash the phase
commits after the task is complete and reviewed (`agents-core:squash-workspace-commits`).

The dispatch rules, status vocabulary, fix-loop cap and `Ruling:` format come from the
`agents-core:subagent-protocol` skill; this skill only says when to apply them.

## Required outcome

- Every phase acceptance criterion is met and the required checks pass.
- Each completed phase has its own commit, made by the execution worker, and a `committed` row with its SHA in
  `_runs/<TASK-ID>/state.md`.
- Each phase passed an independent review sized to the phase (step 5.6), or every open finding
  carries a `Ruling:` line.
- The final whole-task review reports no blocking or acceptance-failing findings.
- Residual concerns are recorded as non-blocking.
- Every decision taken without the owner has a `Decision:` line in `state.md`.

If a phase does not converge within the fix-loop cap, or the final review does not converge in one
fix wave, decide or park, and keep working: extend the rounds yourself while the open findings shrink,
within the run's repair ceiling, with a `Decision:` line; once they stop shrinking, park the item and
go on with the work that does not depend on it. Never loop on findings that do not shrink.

## Run to the end

A run is finished when every row is `committed` and closeout is done, or when every row left is
`parked` or `blocked`. Apply this across **all** accepted tasks. After dispatch, wait for the workers in the
open turn: one blocking wait, never a poll ([references/context-budget.md](references/context-budget.md)
§"Waiting and status reads"). Match results to their gates and have the execution worker checkpoint the
evidence. A worker can send a progress message with an artifact while it is still running. Before final
closeout, collect its terminal result and verify every assigned action is closed.
At each phase handoff dispatch the next authorized worker before ending the turn. If the owner
defers one item, park that item and its dependants and continue independent work. Reverting an
existing change or undoing a commit needs authority for that action. Honor an explicit run-wide stop.

- Step 3 arms the run guard. From then on a turn may end mid-run only when the last message carries,
  on a line of its own, `Run: WAITING <live task or timer ID> <optional description>` or
  `Run: BLOCKED <what only the owner can decide>`; a Stop hook sends anything else back to the first
  open row. An out-of-turn `WAITING` requires a running job **and a verified way to wake this
  coordinator on this client**. Without that mechanism, use the native wait in the open turn,
  even when the guard is unavailable. A worker notification alone cannot collect its result. `BLOCKED` is for when
  no open row can proceed without the owner. A merge is never a stop: `at pr merge`, and on a refusal
  stack the next work with `at pr stack <url>`. Under an owner grant (an `### Unattended run` section
  or `at grant`) the only stop is `Run: BLOCKED owner-only: <one item of the task's Owner only: line>`;
  `Run: BLOCKED owner: <text>` is for a run with neither. `Merge pending:` PRs never keep a run open;
  the final notice lists them.
- Every run, marked `Execution: unattended` or not, applies the decision classes of
  `agents-core:unattended-run` step 5: a decide-class item (another round while findings shrink, a
  step existing evidence covers, a scope-preserving choice) you decide and log as a `Decision:` line;
  an owner-only item you park, and continue with what does not depend on it. An owner-started run
  reads level `decide` unless the owner set another.
- Only an owner-only item reaches the owner, through `agents-core:ask` once, never as a bare sentence;
  under a supervisor through `at sup ask`. Batch every open question into one ask per wake. Until it
  is answered, every later progress or status message keeps `Needs you: <the question, one line>` just
  above its `Run:` line, never asking it again; the Stop hook notifies the owner.
- Answer a status question with a progress update in the open turn. For each accepted task give
  its latest verified result, active worker or next action, and concrete blocker if any. Resume
  dispatch or waiting immediately. `at task status` can read checkpoints without a model turn.

## Process

### 0. Pick the rung

At the start and on every resume of a multi-part task, run `at task waves <TASK-ID>` (by hand without `agents-tasks`:
the start rule in `agents-tasks:task-ledger` references/todo-convention.md §"Planning parallel work") and print its
wave plan. A wave with two or more units selects the parallel rung without asking, unless the owner asked for serial.
Write the wave note (`agents-core:execute-parallel` step 1) even when every wave has one unit, name the running
lanes in each status, and give a driver run `--lanes 3`. Dispatching one unit while another of the same wave sits
idle needs a `Decision: sequential — <reason>` line.

| Rung | When | What runs |
|---|---|---|
| trivial | a one-sentence diff, not a tracked task | one scoped implementer, independent review sized to the repository, execution worker for authorized checks and commit |
| **small** | scope fence ≤ ~10 files, no large trigger | one scoped implementer per phase and reviewers sized to the effective policy (step 5.6) |
| **large** (tier `risky`) | any large trigger | thin orchestrator: `plan-critic` architecture review, fresh `implementer` per phase, reviewers sized to the phase, `security-auditor` only on its surface; one unanchored final reviewer plus the peer |
| parallel | a wave holds ≥ 2 phases (`After:` lines and disjoint `Files:`), the task says `Execution: parallel`, or a parent task has ≥ 2 children that do not block each other | `agents-core:execute-parallel`: lanes in worktrees, each lane on its own rung, then integration |
| program | too big for one task, way ahead unclear | `agents-tasks:wayfinder`; each resulting task runs its own rung |

**Large triggers** — any one is enough; record which in `state.md` as `mode_reason:`:

- a phase whose scope fence exceeds ~10 files;
- a security surface (auth or sessions, input parsing or deserialization, subprocess/shell/file-path
  handling, network or HTTP, secrets/config/env, permissions or ACLs, SQL or query building, crypto,
  CI or hook configuration, new dependencies, error handling and logging of user or target data,
  persistence of reports or evidence, redaction), a data migration, a public interface or contract, or
  more than one repo (`Repos` row);
- a `### Design` section or `Spec refs` other than `self`;
- `Execution: orchestrated` in the task metadata, or the user asks for full review;
- a small run's phase blows its context or exhausts its fix loop → escalate mid-run: set
  `mode: risky`, retain its findings and consumed allowance. Resume only while that gate has budget.

A run never de-escalates. Write `mode:` and `mode_reason:` into `state.md` when you open it (step 3).
`mode:` holds the review tier, `small`, `normal` or `risky` (old name `large`, still read). "Large mode" below
is `risky`; "small mode" covers `small` and `normal`. A tier never waives a review the policy requires.

Detect the dispatch surface before requesting any repository action. Use
[Claude](references/runtime-claude.md) or [Codex](references/runtime-codex.md). If this session
cannot dispatch, follow [Unavailable dispatch](references/inline-execution.md). A worker may
launch `at task run <TASK-ID> [--mode small|normal|risky|auto]` as the delegated driver
([references/run-state.md](references/run-state.md) §"Scripted driver", `--harness oc-glm` included). A pasted
plan or a `docs/_plans/` file without `agents-tasks` uses the same loop with hand-written briefs
(§"Without agents-tasks" there).

### Review gates and repairs

Before the first review dispatch and before any repair, the execution worker resolves the effective
review decision for the gate and reserves each native repair, as in
[references/review-gates.md](references/review-gates.md).

### 1. Resolve and normalize the input

Read the task or plan file. Extract the phase list, phase-level and whole-plan acceptance criteria,
task-local `### Specification` / `### Design` and `Spec refs`, required checks (related tests, any
explicit e2e requirement), the expected files and user-facing behavior, and where progress is recorded.

**Resume check.** If `docs/tasks_manager/_runs/<TASK-ID>/state.md` exists, this is a resumed run:
follow [references/run-state.md](references/run-state.md) §"Resume" (verify every recorded commit
exists, re-read `Ruling:` and `Interface:` lines, continue at the first row that is not `committed`).
Never re-run a committed phase; never rebuild the state file from chat memory.

Task files use their `## Execution log` and phase checklists (the first execution appends the log
section). `docs/_plans` files get their checkboxes ticked and a lightweight `## Execution log` if none
exists. A pasted plan is first written to a durable plan/task file with phases, criteria and checks.

If phases, acceptance criteria, or checks are missing, normalize the plan before implementation. A
normalization that changes scope or creates product decisions needs the user's approval; one that
only clarifies execution mechanics is recorded in the execution log. Rewording an activity criterion
("run the soak test") as the outcome it proves, with a `Decision: drop` line for the step, is not a scope change.

For task files, resolve the spec sources in the order given by the `agents-tasks:task-ledger` skill
(references/spec-lifecycle.md) and record each source and its status in one execution-log line:
`draft` / `accepted` are planned intent, `implemented` is evidence only when backed by code, tests or
task history, `partially-implemented` is split into live and remaining behavior, `superseded` points
at its replacement or is ignored with the uncertainty noted.

### 2. Resolve repo scope, branch policy and autonomy

Single repo on its default branch with no `Repos` row: record `work_mode: default-branch`, `autonomy: L1`
(or the task's stricter `Autonomy`) and move on. Otherwise resolve each repo's work mode, branch and
effective autonomy as in [references/repo-scope.md](references/repo-scope.md). No level authorizes deploy or
release; merges go only through `at pr merge <PR-URL> --task <ID>`, and a refused code PR is stacked on, never a stop.

### 3. Protect the worktree and open the run

1. `git status --short`. Unrelated dirty changes outside the phase scope stay untouched (stage with
   explicit pathspecs); unrelated changes inside files the phase must edit: stop and ask.
2. Record the base revision (`git rev-parse --short HEAD`) in the execution log.
3. Open the run state (skip on a resumed run):

   ```bash
   at task run-state init <TASK-ID> --base <rev> --branch <branch> --work-mode <mode> --autonomy <L?> --runtime <claude|codex>
   ```

   then add `mode:` and `mode_reason:` to its frontmatter. Update rows afterwards with
   `at task run-state set <TASK-ID> --phase N --status <S>`, not by hand. When the code diff lives in another checkout
   than the one holding `_runs/` (the task's `Repos` row, paths in `.local/repos.map`), add
   `--code-repo <path>` to `init` (or `code_repo:` to the frontmatter): step 7 and the peer gate use it.
   With `--code-repo`, `--branch` is the code checkout's branch. Without `agents-tasks`, write `state.md`
   by hand from [references/run-state.md](references/run-state.md). Only when the owner asked, in
   their words, for the other CLI to implement this run, add `implementer: <codex|claude>` and a
   `Decision:` line quoting them (`agents-core:subagent-protocol` references/peer-check.md
   §"Peer implementer"). For a provider request limited to one assignment, keep its scope in
   that brief. If an adapter requires a run-wide grant that the owner has not given, report
   that mismatch and ask before widening the grant or substituting a provider.
4. Arm the coordinator on start or resume, yourself or through the first execution worker:
   `at run-guard arm --coordinator <TASK-ID|state.md>...`. Include every task in the authorized
   chain, or the run-state path for a plan without a task ledger. Confirm the marker belongs
   to the requesting session. If the identity or hook is unavailable, record that and use the in-turn
   wait above. The guard ends itself when the tasks are archived; `at run-guard disarm` is the owner's.
   When the task's `### Unattended run` section says `Watch: on`, arm with the watchdog instead
   (`--watch` and its caps, [references/watch-and-heartbeat.md](references/watch-and-heartbeat.md)).
5. Heartbeat, for a task marked `unattended` where the harness has a scheduler: schedule the
   recurring run guard check in [references/watch-and-heartbeat.md](references/watch-and-heartbeat.md)
   §"Heartbeat", and cancel it at closeout (step 8).

Never use destructive cleanup to get a clean tree.

### 4. Architecture review (large mode only)

Dispatch a read-only `plan-critic` on the strongest model with the architecture brief from
[references/briefs.md](references/briefs.md) §"Architecture review". `BLOCKED`: stop and ask the user
or fix the plan. `REVISE`: update the plan/execution log, rerun or explicitly reconcile, then
proceed within the stable plan’s remaining critique allowance. This review satisfies the
task convention's plan-freshness review when it covers freshness and applicability. Small mode
relies on the pre-implementation note in the task file and skips this step.

Peer check: in parallel, the same brief goes to `at peer run --role plan-critic` →
`architecture-review-peer.md`, per `agents-core:subagent-protocol` §"Peer check".

### 5. One phase at a time

Continue at the first uncommitted phase. Workers read the checkout and reports. The requesting
thread keeps returned paths, decisions and verdicts in context.

**Context budget.** Past the budget (`git config agents.contextBudget`, ~150k tokens) do not start another
phase: finish the current one, write the `Note: handoff:` line and end on `Run: HANDOFF`, as in
[references/context-budget.md](references/context-budget.md).

1. **Gate.** `git status --short`; run the phase's baseline checks. If a required check already
   fails, stop unless the failure is clearly unrelated and recorded as an accepted baseline. Under a
   supervisor, also read `at sup inbox --task <TASK-ID>`: a context budget note there means hand off
   instead of starting the phase, a token budget note means park.
2. **Brief.** `at task brief <TASK-ID> --phase N` writes `_runs/<TASK-ID>/phase-N/brief.md` (write
   it by hand with the same headings without `agents-tasks`). Append under `## Orchestrator notes`:
   work mode and autonomy, the **scope fence** (files and directories this phase may touch), every
   `Interface:` and `Ruling:` line from `state.md`, and any step-1 clarification. Implement only that
   phase; if the brief would need a later phase's work, update the plan first.
3. **Mark.** Row → `implementing`, `Attempt` +1, `Phase N: BASE <rev>` line.
4. **Implement.** Dispatch one scoped `implementer` with the prompt from
   [references/briefs.md](references/briefs.md) §"Implementer";
   on `NEEDS_CONTEXT` answer inside the brief's orchestrator notes and re-dispatch, on `BLOCKED`
   triage per `agents-core:subagent-protocol`. Never re-dispatch an identical prompt. With
   `implementer:` in `state.md`, in either mode, the peer implements instead: the same brief goes
   through `at peer run --role implementer --state <state.md> --phase N` → `phase-N/report.md` (fix rounds →
   `report-fix-R.md`), and you do not edit code yourself. Never start `codex exec` or `claude -p` by hand
   for any role.
5. **Package.** `git diff <BASE> -- <scope fence> > _runs/<TASK-ID>/phase-N/diff.patch`
   (git-ignored, regenerable), then `at task size <TASK-ID> --phase N` → `phase-N/size.md`: lines per
   file before and after, code/test/fixture split, a `Flagged:` line for growth that needs a reason (hand-write
   the same table without `agents-tasks`). Row → `reviewing`. An implementer that changed nothing is
   reviewed against the run's diff since `base_rev`.
6. **Review**, read-only; each reply *is* the report, and the stop hook saves it to the prompt's
   `Report:` path. Check the file exists and keep only the verdict block in mind; open the file only to
   adjudicate a finding or write `findings-R.md`. Dispatch every agent whose reply is a report
   (implementer, reviewers) in the background where the harness allows it. A missing file: save a
   background agent's reply from its output file with the `jq` line in runtime-claude.md §"Failure
   handling", never by retyping; a foreground reply is re-requested from the agent by message (resume
   it: "reply again with the `Report:` line"). A peer
   run's report is its `--out` file; point at it, never copy it. The hook never overwrites a file, so
   preserve the old report and use a distinct receipt and report path for an authorized changed dispatch. The spec judgement is the **phase checklist**; task-wide acceptance
   criteria are verified once in steps 6–7, so a reviewer that fails a phase for a later phase's
   criterion is answered with that, not with a fix round.
   - **Size the review to the phase** (`agents-core:subagent-protocol` §"Review round"). A **small
     phase** (one concern, under ~150 changed lines in `size.md`, nothing that calls the security
     audit below) gets one `reviewer` `Stage: both`, prompt from briefs.md §"Single reviewer" →
     `review.md`, in either mode. So does a phase whose diff touches only docs, plans or run files,
     whatever its size; a peer run joins it only when `agents.peerRequired` is `true`.
   - Any other phase that is not docs-only, small mode, in parallel: that reviewer, and `reviewer` with briefs.md §"Second
     reviewer" (tests and failure paths) → `review-2.md`. Both must pass; together they fill `Spec`
     and `Quality`.
   - The quality judgement (and `Stage: both`) reads `size.md`: a flagged file whose growth no
     checklist item, finding or report line explains is an important finding; an unjustified fixture or test-ratio flag is critical (stricter than a
     code flag: bulk data growth has no logic to review); a file that grew in a
     phase meant to dedup or shrink it is critical. A `Shape:` line under the phase heading is
     checked like a checklist item.
   - Any other phase that is not docs-only, large mode, in parallel: `reviewer` `Stage: spec` → `review-spec.md`;
     `reviewer` `Stage: quality` → `review-quality.md`.
   - `security-auditor` → `review-security.md`, in parallel with the above, only when the phase's diff
     touches auth or sessions, input parsing, secrets, or an external boundary (network, subprocess or
     shell, file paths from input); else `n/a`. The wider step 0 list makes a run large; it does not
     by itself call the audit.
   Record each `Verdict` and findings count in the row.
7. **Fix loop.** Have the execution worker snapshot the complete pre-fix worktree, reserve the repair against its gate and group open items by invariant, failing behavior and affected path. While any verdict is `FAIL` or a blocking finding is open: the fix loop from
   `agents-core:subagent-protocol` (effective gate cap, default three rounds; §"Fix loop" there defines blocking:
   `(diff)` origin only). Write the numbered blocking findings to `phase-N/findings-R.md` and every other finding
   to `phase-N/followups.md`; in either mode hand the findings path to the scoped implementer with the round
   prompt; row → `fixing`; after the fix, `at task size <TASK-ID> --phase N --fix R` →
   `phase-N/size-fix-R.md` and a `Note: Phase N fix R: code net +N (<files>)` line in `state.md`; one re-review reads only `findings-R.md`, the fix diff and that size file, never the
   whole phase (`phase-N/re-review-R.md`; a security finding goes to the `security-auditor` →
   `re-review-R-security.md`). Reopen another perspective when the repair changes its boundary. Distinguish newly demonstrated critical regressions or unmet criteria from advisory suggestions and record each disposition.
   **Structural-round rule:** when rounds 1 and 2 each grew the same code file, round 3 is not a third
   guard: it uses the structural prompt from briefs.md §"Fix round" on the strongest model. If that
   round still grows the file, row → `blocked` with a note naming the shape problem, and ask the user;
   do not adjudicate it away with a `Ruling:`.
8. **Adjudicate at the cap.** While the blocking count shrank in the last round and the gate is under its repair
   ceiling, extend by one repair with a `Decision:` line (run-state.md §"Scripted resume and objective budgets").
   Otherwise decide each still-open finding and record a `Ruling:` line in `state.md` through the execution worker. A remaining required failure stays blocking. A finding whose acceptance loses data or evidence
   needs the owner's ruling in chat (`agents-core:subagent-protocol` §"Fix loop"), not yours. If every path forward is a guess, row → `blocked`,
   preserve the failing input, worktree and smallest decision needed. Escalating mode retains the consumed allowance.
9. **Verify and record.** After a repair, run the failing case first. The execution worker then
   runs required phase checks and the required suite, records revision and output, and shares the
   evidence with reviewers. Rerun affected checks after later repairs and keep the commit gate. The implementer returns
   any long-running check to the execution worker. Before a batch of
   jobs over ~5 minutes each, list each job and the resource it holds, run those that share none
   concurrently up to each resource's limit, write `Schedule: <steps, wall time each, total>` to
   `state.md`, tell the owner the total, and re-estimate when a step runs 30% over. A resource another
   session may use is taken with `at lease run <resource> --ttl <estimate × 1.5, minutes> -- <command>`.
   Exit 3 means held: retry only on 3, as a job (`at job run --name <resource>-lease -- sh -c 'while :; do at lease run …;
   rc=$?; [ "$rc" -ne 3 ] && exit "$rc"; sleep 60; done'`, then `at job wait <resource>-lease`, again on exit 124),
   never by messaging the holder. Tick
   the phase checkboxes, update `Updated` and `Last executed`, append a ≤ 10-line execution-log entry
   (what changed, verdicts, rulings, the `Total:`/`Flagged:` lines of `size.md`,
   `see docs/tasks_manager/_runs/<TASK-ID>/phase-N/`). Add any interface later phases depend on as an
   `Interface:` line. Run `at ledger sync`.
10. **Commit.** The execution worker stages the scoped files, task or plan, and run directory
    with explicit pathspecs and creates the authorized phase commit.

    ```text
    <type>: <phase outcome>

    What changed:
    - <concise summary>

    Why:
    - <phase acceptance or user outcome>

    Checks:
    - <command>: <result>
    - reviews: spec <PASS|FAIL>, quality <PASS|FAIL>, security <PASS|FAIL|n/a>; rulings: <n>
    - size: +<A>/−<D>, code net <±N>, test net <±M>; flagged: <files or none>
    ```

    `<type>` is `feat`, `fix`, `chore`, `docs`, `test` or `refactor`. Failing commit hooks are fixed
    and the checks rerun; never commit a phase with failing required tests, unmet criteria, an
    unruled open finding, or a task file that does not reflect it.
11. **Close the row.** The execution worker records the SHA, `committed`, `current_phase` and
    `updated`, then runs `at ledger check` and `at task run-state check <TASK-ID>`.
12. **Re-validate the remaining plan.** After a row closes, after a scope change, and before any
    `Cost: high` step: drop each remaining step that existing evidence covers or whose `Needed-if:`
    is false, with a `Decision: drop` line, as in [references/revalidate.md](references/revalidate.md).

### 6. Final validation

Run step 5.12 first. Then run the final required checks; e2e only here unless a phase required it earlier (record why when
e2e is `N/A`; do not invent a harness the plan did not ask for). Run `at task size <TASK-ID> --final`
→ `_runs/<TASK-ID>/size.md` and copy its `Total:` and `Flagged:` lines into the execution log; at
code net ≥ 600 or ≥ 15 files add `Note: PR size <…>; split candidate: <yes|no, why>` to `state.md`
so the human sees the size before a PR exists. Optionally dispatch `spec-validator`
over **all** acceptance criteria (`_runs/<TASK-ID>/validation.md`) when public behavior can be tested independently. A required blind gate always needs a fresh validator with verified isolation. Carry failed checks into the final repair gate below. Keep any repair uncommitted through independent re-review.

### 7. Final whole-task review

The execution worker packages the complete final range in `final/diff.patch` including any pending reviewed changes, then supplies that path to file-only reviewers. Per-phase reviews saw one diff each; this looks at the whole, read-only, in either mode, unseen by
each other. Apply the effective policy and already recorded evidence first. The default large final uses:

- one **unanchored** `reviewer` (`Stage: both`, briefs.md §"Final review 2") → `final-review-2.md`:
  only the goal sentence, the diff range and the consequence checklist, no plan, design, `Ruling:`
  lines or state, so it cannot conform to a decision that was wrong;
- the peer with the anchored brief from [references/briefs.md](references/briefs.md) §"Final review"
  (plan, state, `size.md`) through `at peer run --role reviewer` → `final-review-peer.md`, per
  `agents-core:subagent-protocol` §"Peer check"; its confirmed findings count like a reviewer's. When
  no peer is enabled, a `reviewer` with that brief and the simplicity judgement folded in replaces it
  → `final-review-1.md`.

A separate simplicity pass (`Stage: simplicity` → `final-review-simplicity.md`: avoidable complexity
only, failing on a flagged file with no justification or a code net over the plan's `Shape:`) or an
architecture pass runs only when the task or plan asks for it.

**Peer at the final review of every rung that ends with code commits** (small mode too), not only
large mode. Run it with cwd = the checkout that holds the code diff, because `at peer` is enabled and
`--required` is set per checkout: a peer enabled only where `_runs/` lives never reviews the code. If it
exits 3 and that checkout is `required`, the review is BLOCKED: fix the setup, do not skip it. In `warn` mode
(the default where a peer is listed) exit 3 prints a `WARN` line: the anchored `reviewer` replaces the peer and
the closeout report says so. Before closeout run `at task run-state check <TASK-ID> --final`: it fails when
phases are committed, `final-review-peer.md` is missing and the `code_repo` checkout requires the peer.

- All `PASS` with no blocking finding: tick the task-wide acceptance criteria, record the result,
  proceed to closeout. Non-blocking findings go to `final/followups.md`; closeout files them.
- For a failed check, `(diff)` critical finding or unmet criterion, have the execution worker save the failing
  case in `final-findings.md` and reserve the native `final` gate before dispatch. The standard
  final defaults to one repair. Use remaining authorized waves for distinct, reproducible in-scope failures from independent re-review.
  At exhaustion preserve the example and working tree, continue independent work, and notify the owner when all paths are held.
  Name the task, gate, consumed waves, evidence and smallest decision needed. An unavailable reviewer
  or peer is a capability blocker and consumes no repair.
- A fresh implementer makes the authorized repair and returns its findings report. The execution
  worker records `finish` and snapshots the complete repaired tree, including staged, unstaged
  and new files. Re-resolve the final policy at the trusted bases with the entire repaired path
  set. Capture coverage before re-review and check every newly applicable provider, security,
  acceptance and integration obligation. Run affected required checks and independent re-reviews.
  Preserve the uncommitted repair when a required provider is unavailable, coverage changes or
  the same failure persists. Carry a newly demonstrated failure back through the bounded repair step.
- Only after checks and independent review pass for the current inputs may the execution worker
  commit the reviewed repair, recheck its coverage and continue closeout.

A missing required reviewer leaves the gate blocked with its evidence and remaining allowance.

### 8. Close out the task

After the final review passes, delegate verified tracked-task closeout to the execution worker using `agents-tasks:complete-task` as part of the
authorized work, without waiting for a separate closure request. Only close when the whole task
scope is complete, including other repositories when applicable. Continue an already-authorized
task chain after closeout succeeds; otherwise report its blocker and keep dependent tasks waiting.

Collect the verification and review workers' successful terminal results before authorizing final
closeout. The closeout worker performs the remaining ledger or archive writes and returns their
evidence. Even after its last write, wait in-turn for that worker's terminal result. A committed
row can make the Stop hook report `DONE` while the worker is still running. Use the successful
terminal result to answer the owner directly. On failure, reconcile the writes before retrying.

Merges at closeout: open the hub PR when the hub branch is not the default one, record it as `PR: <url>`
and run `at pr merge` on it in the same step (it waits up to 10 min for pending checks); on a refusal fix
it and retry once, then park it with a `Note:`. Never ask about
a hub PR. List the code PRs still `Merge pending:` (`at pr status`) in the closeout report and the final
notification ("N merges wait for you: <urls>"). While one is pending, write `Awaiting merge: <url> …` in
the task's Execution log and keep the task in `_todos/` as `in_progress`; the run guard then ends the run.

For a standalone plan the closeout worker checks the run-state format and records final review and acceptance evidence. As its last ledger write, append the output of `at run-guard plan-receipt [--expect-commit] <state.md>` to that file. Use `--expect-commit` when the grant calls for a ledger commit. Check the final diff, make the authorized commit and verify its scope before declaring closeout. Report unresolved changes if the grant precludes a required commit. Keep an authorized local-only ledger local. Downstream repos may then use `agents-core:squash-workspace-commits` for
optional history cleanup. Phase commits remain the review and recovery boundary during execution;
never squash early or remove run evidence before closeout consumes it.

## Limits

- **One checkout per run.** A task whose `Repos` metadata spans repos is one run per repo, in the
  order the phases require.
- **Phases run in order here.** `Interface:` lines are then always complete. Independent phases or
  child tasks run as waves under `agents-core:execute-parallel`.
- **Implementers execute what they read.** An implementer with edit and Bash approval acts on the
  repository's content, including anything injected into it; the plugin hooks gate dangerous git,
  shell and secret paths, nothing else. For an untrusted repository use the worktree isolation in
  [references/runtime-claude.md](references/runtime-claude.md) and review the diff package first.

## Quality bar

- The plan/task remains the source of truth; `_runs/<TASK-ID>/state.md` is the source of truth for
  resume — a fresh session continues from the file alone.
- Your context holds paths and verdicts, not report bodies, diffs or test logs; past ~150k tokens a
  phase boundary hands off to a fresh session (step 5).
- Each phase is independently reviewable from its commit and its `phase-N/` directory; required
  checks have command, actor and observed result recorded by the execution worker.
- Required review has independent evidence; every unfixed finding has a `Ruling:` line.
- Unrelated work is neither staged nor committed; a squashed commit keeps the phase/review summary.
- Size is measured at every review point (`size.md`, `size-fix-R.md`, the run's `size.md`), and
  growth is either explained by a checklist item or finding, or is itself a finding.
