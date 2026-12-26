# Steps 0 to 4: start or resume a run

## 0. Pick the rung

At the start and on every resume of a multi-part task, run `at task waves <TASK-ID>` (by hand without
`agents-tasks`: `agents-tasks:task-ledger` references/todo-convention.md §"Planning parallel work") and print its
wave plan. A wave with two or more units selects the parallel rung without asking, unless the owner asked for
serial. Write the wave note (`agents-core:execute-parallel` step 1) even for one-unit waves, name the running
lanes in each status, and give a driver run `--lanes 3`. `at task run --lanes N --check <cmd>` still runs its check before every phase
commit and runs the lanes wave by wave. Start every ready unit at once up to the lane limit, and
refill a free slot when `at task waves <TASK-ID> --done <units> --running <units>` lists a unit whose dependencies
cleared, without waiting for the wave to end. Dispatching one unit while another ready unit sits idle needs a
`Decision: sequential — <reason>` line.

Choose the rung and review tier with [rungs.md](rungs.md): trivial, **small**, **large**
(tier `risky`, any large trigger), parallel (`agents-core:execute-parallel`) or program (`agents-tasks:wayfinder`).
Record `mode:` and `mode_reason:` in `state.md` when you open it (step 3); a run never de-escalates.

Detect the dispatch surface before requesting any repository action: [Claude](runtime-claude.md) or
[Codex](runtime-codex.md); if this session cannot dispatch, follow
[Unavailable dispatch](inline-execution.md). A worker may launch
`at task run <TASK-ID> [--mode small|normal|risky|auto]` as the delegated driver
([scripted-driver.md](scripted-driver.md)). A pasted plan or `docs/_plans/` file without
`agents-tasks` uses the same loop with hand-written briefs and state
([run-state.md](run-state.md) §"Without agents-tasks"). The execution worker resolves the
review decision before the first review dispatch and reserves each native repair before it
([review-gates.md](review-gates.md)).

## 1. Resolve and normalize the input

Read the task or plan file: phases, phase-level and whole-plan acceptance criteria, task-local `### Specification`
/ `### Design` and `Spec refs`, required checks (related tests, any explicit e2e requirement), expected files and
behavior, and where progress is recorded.

**Resume check.** If `docs/tasks_manager/_runs/<TASK-ID>/state.md` exists, this is a resumed run: follow
[run-state.md](run-state.md) §"Resume". Never re-run a committed phase; never rebuild the
state file from chat memory.

Progress goes in the task's `## Execution log` and phase checklists (a `docs/_plans` file gets ticked checkboxes
and a lightweight log); a pasted plan is first written to a durable plan/task file. Missing phases, acceptance
criteria or checks: normalize the plan as SKILL.md step 1 says.
Rewording an activity criterion ("run the soak test") as the outcome it proves, with a `Decision: drop` line for
the step, is not a scope change. Resolve the spec sources in the order of `agents-tasks:task-ledger`
references/spec-lifecycle.md and record each source and its status in one execution-log line; only
`implemented` backed by code, tests or task history counts as evidence.

## 2. Resolve repo scope, branch policy and autonomy

Single repo on its default branch with no `Repos` row: record `work_mode: default-branch`, `autonomy: L3`
(lower only as the task's `Autonomy`, the repo's `Autonomy max` or the owner's words set) and move on. Otherwise resolve each repo's work mode, branch and effective
autonomy as in [repo-scope.md](repo-scope.md). The git rules decide each push at L2 and above.

## 3. Protect the worktree and open the run

1. `git status --short`. Unrelated dirty changes outside the phase scope stay untouched (stage with explicit
   pathspecs). Record the base
   revision (`git rev-parse --short HEAD`) in the execution log. Then `at sessions` in each repo
   the run changes: when another session is live there, compare the files both will touch and settle an overlap now
   (`agents-core:subagent-protocol` references/other-sessions.md).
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
   are archived. When the task's `### Unattended run` section says
   `Watch: on`, arm with the watchdog instead, and for an `unattended` task where the harness has a scheduler
   schedule the heartbeat, cancelled at closeout ([watch-and-heartbeat.md](watch-and-heartbeat.md)).
4. When the run ends in a release or another gated command, run its dry run or gate check before the first dispatch.
5. When the owner delegated review decisions (the prompt, the grant or an `Authorised:` line says so), log one
   `Ruling:` before the first dispatch: the effective fix cap of each gate and what happens at it (file the open
   findings as follow-ups, `at peer cap`, continue). SKILL.md §"Run to the end"
   says what holds at the cap. A chain parent has no state.md of its own:
   `at task status <PARENT>` reports the armed chain and the parent's last Execution-log line.

## 4. Architecture review (large mode only)

Dispatch a read-only `plan-critic` on the strongest model with the brief in
[briefs.md](briefs.md) §"Architecture review"; in parallel the same brief goes to
`at peer run --role plan-critic` → `architecture-review-peer.md`, per `agents-core:subagent-protocol` §"Peer
check". `BLOCKED`: stop and ask the user or fix the plan. `REVISE`: update the plan and execution log, rerun or
explicitly reconcile, then proceed within the stable plan's remaining critique allowance. It satisfies the task
convention's plan-freshness review when it covers freshness and applicability. Small mode skips this step.
