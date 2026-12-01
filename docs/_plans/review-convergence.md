# Downstream agent orchestration and bounded reviews

Approved implementation plan, 2026-12-01. Baseline template commit `5a909b8`. This roadmap covers task intake, checkout readiness, agent selection, implementation, review, supervisor waits, landing and downstream adoption across Claude and Codex. The first release slice addresses repeat review. Later slices improve routing, observability and resource use. A Codex supervisor backend is a decision after the pilot.

## Execute-task thread contract

When the user asks a thread to execute a task, that thread is the orchestrator for the entire run, including small tasks, retries, handoffs and closeout. It briefs workers, dispatches independent reviewers, reconciles their returned evidence, answers status questions and takes decisions within the owner's grant. Pure discussion and questions can be answered directly.

Delegate repo inspection, edits, commands, tests and fixes to scoped subagents. Delegate recording reports, updating run state, authorized commits and closeout to a designated execution worker. Use one writer per checkout at a time and preserve the existing implementer card's commit restriction. Workers receive only the authority the owner granted for their role. Workers return findings and requests for additional roles to the orchestrator. On a scripted path an authorized execution worker may launch the existing driver, which dispatches its role calls and owns persistence. Keep one dispatch owner per stage to avoid recursive orchestration.

If a required worker or peer is unavailable, the orchestrator reports the affected step and latest worker checkpoint. Resume through an authorized worker or compatible adapter when available. The entry thread never takes over repo work. Repo policy controls the number and type of workers, while the entry-thread boundary applies to every execute-task invocation.

## Why this change

Two disposable three-phase fake-harness runs, one per CLI, each dispatched 12 calls and succeeded. Repeating the successful command on unchanged work launched three more final reviewers on each harness. In a separate large audited fixture, only quality failed. With a phase fix cap of two, the first invocation used 12 calls and the unchanged blocked retry used 12 more. Four fix waves across invocations left two findings filenames. These experiments establish dispatch and persistence behavior. They do not measure model quality or latency.

Downstream evidence gives three different failure modes. A stable goal can acquire more reviews by changing task ID. A long design thread can contain several genuine scope changes. A repair can introduce a real regression even after earlier reviewers approved. Compare work within a stable objective, track cumulative effort across its successors, and retain an independent check where behavior changed. Most retained committed phase rows in the two sampled hubs succeeded at attempt one. Focus on the tail and on repeated reviews between gates.

### Baseline and reproduction

At the sampled multi-repo hub revision, 39 committed run-state files contained 77 committed phase rows with a numeric attempt: 61 at one, 12 at two, four at three. The plan-based repo contributed five states and 29 such rows: one at zero, 22 at one, five at two and one at three. Reproduce from each fixed Git tree by selecting paths ending in `/_runs/<id>/state.md`, reading blobs from that revision, and counting numeric Attempt cells in committed phase rows. Attempts are neither model calls nor complete histories. Local changes, deleted run directories and retained session histories represent different populations.

A downstream retrospective reports 31+ reviews across three successor tasks whose result could not unblock the parent. A separate 23-round plan had all reviewers green by round nine before later owner changes. A four-round implementation found genuine regressions. Use all three shapes as anonymous regression fixtures. Sampled background workers also launched 66 reviewers and 14 implementers across nine worktrees. These counts establish where to instrument. No estimate of savings follows from them.

Use the temporary checkout and fake CLI fixtures in `scripts/tests/test_task_run.py` for repeated success, `grow` for repeated failure, `scripts/tests/test-at.sh` for peer gate sequencing, and `scripts/tests/test_task_brief.py` for final evidence. Add coverage for the existing lanes and hook suites where those entry points change. No live model call is required for these assertions.

## What already exists

- `plugins/agents-core/skills/subagent-protocol/SKILL.md` already defines three phase fix rounds, narrow re-review, and the admission rule for new findings. `execute-plan` allows one final repair wave. `spec-workflow` has its own three-cycle stop. Keep those different units explicit.
- `plugins/agents-core/lib/task_run.py` already has run state, per-run locking, fix reports, status validation, and an unattended disposition at cap. Its re-review prompt requests the entire diff. Its final stage runs again after all phases have committed. Parallel lanes also have a distinct integration check in `task_lanes.py`.
- `plugins/agents-core/lib/peer.py` keeps push-gate counts and patch stamps in the code checkout. A review stamp shows the review occurred. Final acceptance also needs a valid verdict or authorized disposition. `task_brief.py` currently checks for the final peer report's existence in the required-peer case.
- Owner instructions, project repo maps, checkout-local peer enablement, opt-in stronger review and explicit run flags already exist. The sample includes a hub requiring two perspectives plus a named peer, a solo plan-only repo, and a documentation change reviewed jointly across phases. Prior worker-efficiency and run-cost plans cover wait overhead and patch stamps.

## Decisions for implementation

A fix wave is one implementation attempt against a set of open findings. Multiple reviewers on the same wave consume separate dispatches but share its wave number. An unavailable provider, incomplete report, or crash has an operational status. Each attempted dispatch remains visible. A formatting retry must have a finite allowance. It cannot start a new defect-fixing wave.

Review identity includes the objective or explicitly linked predecessor, gate, affected checkout(s), base and reviewed content, criteria, required perspectives/provider and effective policy. The budget belongs to the stable objective and gate. A new fix revision changes the evidence to check but preserves the consumed budget. Hub report-only commits should not invalidate code evidence. Include relevant uncommitted changes, new files, tests, contracts and config in the identity. Treat ambiguous coverage as requiring validation. Keep push authorization bound to the existing push rules.

## Implementation order

### 1. Make completed and exhausted scripted runs safe to repeat

Start with `task_run.py`, its existing state/artifact handling, and `scripts/tests/test_task_run.py`. Deliver before adding repo settings.

Persist a final outcome, covered revision/range, criteria and applied checks. Acquire ownership atomically before opening or initializing run state, then reload the latest state under the lock. Current acquisition checks existence and writes separately, and the runner reads state before acquisition. Reserve each dispatch under ownership before launching it. Reconcile stale ownership by identity, including host and live process checks, and keep recovery bounded. Store distinct fix evidence and consumed wave numbers across retry, handoff and small-to-large escalation. Preserve unfinished work. A retry of a known exhausted gate returns its blocker and next decision immediately. A changed input can invalidate coverage without replenishing the budget. A deliberate extension records who authorized it, why, a finite extra allowance and its scope.

**Regression checks**

Synchronize two launches of a fresh run and two resumes of the same completed or interrupted run. Only one caller can initialize or consume an attempt. A stale-owner recovery must preserve a replacement owner’s lock. An unchanged successful rerun on each fake harness launches zero agents. Unchanged exhausted retry launches zero. Changed code or criteria invalidates applicable evidence. Metadata-only bookkeeping preserves it. Interrupt immediately before and after a dispatch or artifact write. Recover completed evidence once, or surface an indeterminate attempt with a bounded recovery decision. For legacy runs with incomplete evidence, reconcile existing artifacts once and identify precisely what still needs checking.

### 2. Scope re-review to the repair

Modify the existing prompt builder, diff packaging, reviewer selection and native briefs. Reuse existing findings and size reports. Keep a single set of convergence rules.

Group findings against a criterion or invariant, failing behavior and affected path. The orchestrator reconciles duplicate findings and dispatches a worker to record each disposition and its evidence. Capture the pre-fix state, including worktree changes. Give the relevant reviewer the open items and actual fix delta. Retain the initial whole-phase review. Reopen another perspective when the repair affects its boundary. Admit a newly demonstrated critical regression on a realistic input or an unmet acceptance criterion. Record unrelated suggestions for later. Return a deterministic final decision if the cap or a repeated unresolved finding leaves no credible next fix. A required failing check stays blocking. Preserve existing explicitly authorized dispositions for advisory findings.

**Regression checks**

Quality-only repair does not invoke successful spec and security reviewers again when their coverage is unaffected. Security-sensitive repair triggers security review. Independent reviewer catches a regression introduced by the repair. Duplicate wording and line movement do not grant more rounds. A different real defect remains distinguishable. At cap, hand back the failing case, evidence, worktree and smallest decision needed. Unattended independent tasks can advance under existing rules.

### 3. Resolve downstream requirements once and expose the result

One shared resolver consumed by native briefs, scripted runs and closeout. Add a small optional versioned project policy only for settings existing inputs cannot express. Use stdlib and inert data. No executable expressions or additional service.

Start with required review perspectives/providers by gate, bounded fix allowances, and an optional path rule for a sensitive area. Keep advisory thresholds separate from acceptance criteria. Use established defaults for repos without new settings. Resolve policy in each code checkout at a trusted starting revision. Add the hub's integration requirements. Record source and value for each effective requirement. Local provider enablement remains local consent. An unavailable required provider produces one actionable preflight result before model dispatch. Task-written text cannot relax an owner requirement. Policy changes mid-run require explicit reconciliation. Existing free-form repo instructions remain authoritative. Migrate them explicitly, never assume a parser understood prose.

Use the same decision in Claude and Codex native instructions and the scripted driver. Native prompt compliance is advisory unless the dispatch surface exposes an enforceable hook. Record this limitation and enforce evidence requirements at the existing final/closeout check. Native agents need a small CLI entry point to read/record the decision around dispatch, including on resumed runs. Show proposed roles, scopes, applicable caps and existing evidence in dry-run output. A declared single-phase final still needs every required perspective. Solo plan-only work needs no fabricated task or PR. Keep model selection separate from independence and role requirements.

**Regression checks**

Default repo, solo plan-only repo, docs-only combined review, strict hub plus sibling, two siblings with different requirements, optional and required peer unavailable, caller equals only enabled peer, and untrusted task attempting to weaken policy. Verify both harnesses predict the same gates and reasons. Retain local consent and existing required checks under rollback.

### 4. Carry evidence across gates and bound successor work

Extend the existing final, verify, archive, parallel integration and peer paths. Reuse the gate decision from phase 3. Keep the planning and task identity additions small.

Final review can satisfy closeout only where reviewed range, criteria, checks, independence and disposition match. Spec-blind validation requires a separately recorded blind dispatch with the allowed inputs. A code-aware reviewer cannot satisfy it. Re-run any required fresh acceptance commands at closeout. Cross-repo integration and post-merge behavior get their own checks. Preserve repo-qualified commits and review references through archive. For a required peer push, reserve an attempt atomically before dispatch. Key the gate on its integration target and scope. A fix changes the reviewed contents within that gate. An omitted rerun flag, changed bookkeeping SHA or concurrent caller cannot silently reset the count. Genuine new work starts a distinct gate with a recorded reason. Test stale reservations, moved HEAD, patch-equivalent history and detached HEAD. Never reuse an invalid or failed reply as passing acceptance.

For a stable plan, stop repeated critiques on unchanged evidence. A genuine change of requirements reopens the affected criteria. Retain completed decisions elsewhere. For successors explicitly created to continue a blocked objective, carry its rulings and consumed allowance. At exhaustion, require evidence of a changed design, a necessary consumer or a decision authorizing more work. For a planning REVISE, allow one further critique on changed evidence per stable plan scope, then request disposition on unresolved blockers. Reconcile this with the existing planning rubric. Preserve the separate three-cycle stop of spec-workflow. Skip heuristic title matching. Show cumulative rounds across scope revisions and successors. Carry stable references through archive. A new task with a genuinely independent outcome gets its own budget.

**Regression checks**

Final plus verify plus push on the same change runs each distinct obligation once. Repair of one sibling invalidates affected integration coverage. Amended plan or approved extension records its reason. Successor rename cannot restart an exhausted objective. Two concurrent push requests for one gate result in one reservation. Interrupted peers do not create an unbounded retry path.

### 5. Make role selection and permissions consistent

Depends on phase 3. Implement after phase 2 so changing the role roster cannot hide a retry defect. Update the source role cards, generator where needed, runtime briefs and harness adapter. Review generated role files via the existing build. Route small tasks to one scoped implementer. Size independent review to the effective repo policy. Update the small-task implementation, fix, phase verification, final-fix and inline fallback paths in `agents-core:execute-plan`, its runtime references and the downstream seed routing to use the entry-thread contract.

| Task at dispatch | Role | Inputs and permissions |
|---|---|---|
| Establish ownership, API behavior or prior art | researcher | Focused question and source roots. Read access. |
| Challenge an uncertain design, dependency or migration | plan-critic | Plan, constraints and acceptance criteria. Read access. |
| Implement an approved slice | implementer | File scope, checks and one writable checkout. Return changed files and check results. |
| Persist approved results and integrate a slice | designated execution worker | Persist reports, run authorized integration checks, commit or close out within the existing grant. |
| Verify correctness or failure behavior | reviewer | Reviewed range, relevant criteria and evidence. Read access. |
| Review changed trust boundaries | security-auditor | Relevant boundary and diff. Read access. |
| Verify public acceptance independently | spec-validator | Fresh context, public interface and criteria. Isolated writable test area. |

Have the designated execution worker persist returned reviewer reports outside the reviewer’s read-only workspace. For scripted Codex, replace unconditional unrestricted execution with role-specific sandbox and hook-trust handling. For Claude, check shell access as well as file-edit tools. For native dispatch, use named roles where exposed and otherwise supply the role contract explicitly. Verify actual capabilities before labeling a dispatch read-only or blind. When a surface cannot supply required isolation, select an available compatible adapter or report the missing capability before launching it. Docs and tiny changes can combine phase and final coverage under the effective repo policy. Independent writers need disjoint worktrees and an integration check.

Continue a Claude implementer for an early fix if the same session and scope survive. Use a fresh Codex dispatch with findings, fix diff and paths to prior implementation reports under the existing adapter. Start blind validators without that history on either runtime. Record requested and effective role, model, effort and fresh/resumed status when exposed. Show unknown for unsupported fields. Preserve owner model choices until outcome data supports a change.

**Regression checks**

Trace the requesting thread and worker identities on native Claude, native Codex and worker-launched scripted runs. For small, multi-phase, resumed, repair, final and closeout cases, assert that the entry thread only coordinates, every repo tool action belongs to a worker or its driver, and review remains independent. Disable dispatch and verify one blocker with zero parent-side repo calls. Run shared fixtures through both harness adapters. A reviewer’s attempted tracked edit, including through shell, must fail. An implementer can edit its permitted checkout and run its checks. A validator can write its tests without inheriting implementation notes. A missing named-role selector preserves the contract or returns a specific capability error. Run a small harmless native smoke test per available surface in the pilot. Mock CLI tests alone cannot establish sandbox enforcement.

### 6. Validate worktrees and remove repeat supervisor waits

Begin worktree checks and lease replay after phase 1 establishes durable state. Wire the required-provider preflight after phase 3 supplies the resolver. Reuse existing supervisor events, worker wake logic, repo map and host leases. Apply to current Claude pack workers. Standalone Codex runs can use the same local readiness check.

Before dispatch, resolve the hub and actual writable checkout, verify provider availability and check prerequisites for the selected expensive test. Before acquiring a scarce lease, repeat a cheap readiness check in that worktree if its inputs changed. Use a cheap owner-selected local check from the trusted checkout configuration. Resolve its approved definition at the starting revision and execute it in the actual worktree. It must complete before taking the resource lease. The existing supervisor operator runs scripts under a lease and remains the entry point for the resource-bound test. Keep arbitrary executable strings out of shared review policy. A missing dependency should identify the failing checkout and required setup.

Replay the observed occupied-lease and delayed-answer sequences against the existing queue before changing scheduling. Coalesce repeated needs for the same worker and resource. Distinguish an answer wake from recovery of a dead worker. An exhausted review budget should park once, show the owner the decision, and leave independent children runnable. Land only after the required evidence exists and preserve existing dirty-worktree protections.

**Regression checks**

Two workers compete for one resource. The second queues once, wakes on release and acquires once. An invalid checkout fails before acquiring the lease. A held lease, unavailable peer, pending owner decision or exhausted review allowance cannot trigger repeated model calls on each tick. Exercise existing supervisor ask, watch, worker and landing tests. Preserve supported resume behavior and release the lease on failure.

### 7. Make the reports usable for tuning

Begin recording the baseline before phase 1. Extend existing run records and `task_report.py` / `sup_digest.py` as fields become available. Keep a single dispatch identifier through reservation, result and report. Record gate, scope revision, role, requested/effective model, finding disposition, elapsed time and provider-reported usage where available. Separate worker time, reviewer activity, resource waits, owner waits and supervisor ticks. Parallel agent minutes can overlap. Bind timing to identifiable events and mark incomplete intervals unknown.

Preserve ordered repo-qualified implementation and fix commits when live state is removed. Group findings by outcome so a maintainer can see which review fixed a defect, repeated an existing finding or deferred an advisory issue. Expose the blocking condition, next decision and remaining allowance through existing task status and morning reports. Store references and aggregates. Private chat transcripts and source contents stay outside portable reports.

**Regression checks**

An archived cross-repo task lists the same implementation and review-fix commits as its live report. Replaying a reservation produces one dispatch entry. A normal wake is counted separately from a dead-worker restart. Missing provider cost remains unknown. Report aggregate counts can be reconciled to their recorded events. Use `scripts/tests/test_task_report.py` and `scripts/tests/test_sup_digest.py`.

### 8. Pilot and release

Start with scripted replay on frozen fixtures. Compare native dry-run decisions against those fixtures. Pilot on an opted-in strict multi-repo pack and a solo plan-based change. Add a docs-only example. Record tasks, scope revisions and complete denominators. Compare repeat dispatches on identical inputs, broad vs scoped re-reviews, time blocked by reason, required perspectives satisfied, fixes attributable to each round, and post-review escapes. Report elapsed time separately from summed agent time. Missing cost data stays unknown.

Release requires worker-attributed execution for every execute-task trace, zero duplicate final dispatches on unchanged replay and zero silent budget resets. Show coverage for every mandatory acceptance, security, peer and integration check. Both harnesses must detect seeded late regressions and pass the repo regression suite. Compare pilot escapes against repo history and manually inspect each serious escape before widening rollout. Small samples cannot prove quality equivalence. Disable optional repo overrides to revert policy selection. Keep historical review records readable.

Run targeted fixtures during each phase, then the repo's build check and `bash scripts/tests/run-all.sh`. Update source skill files and regenerate derived artifacts where required. Release through the existing shared-version workflow after pilot acceptance.

## Rollout and ownership

| Milestone | Work | Exit decision |
|---|---|---|
| Baseline and first fix | Capture the existing fake-harness counts and pilot denominators, then deliver phases 1–2. | Maintainers can release these fixes independently when replay and quality fixtures pass. |
| Downstream policy | Deliver phase 3, then phases 4–5 against the same effective policy. | Shadow dry-runs in a strict hub and a solo repo agree with owner instructions. Enable per repo after resolving differences. |
| Operations and reporting | Deliver phase 6 and finish phase 7. Use phase 1 identifiers and phase 4 archive evidence. | Readiness, queue and archive fixtures pass. A maintainer can explain a blocked run from its report. |
| Adoption | Run phase 8 on comparable downstream work. | Record task mix, duplicates, escaped defects, owner waits and usage coverage. Retain conservative defaults where evidence is inconclusive. |

Template owns dispatch, evidence handling, generic policy defaults, CLI capability checks, and generated role files. Downstream maintainers own required perspectives/providers, accepted risks, readiness commands and rollout. Supply seed examples and migration guidance for existing repos. Preserve downstream-owned instructions when updating plugins.

After the pilot, decide separately whether to add Codex-native supervised packs. Compare unmet demand with the interactive and single-checkout scripted paths. Require demonstrated start, wake, cancellation, resume, capability isolation and usage reporting on the intended Codex surface before promising support. Evaluate cheaper model routing only with comparable tasks and attributable review outcomes.

## Risks, decisions and scope control

The hardest choice is what invalidates evidence. Start conservatively with exact inputs and explicit links, then narrow only with fixtures proving safe reuse. A per-file hash alone misses indirect dependencies. A SHA alone reacts to unrelated bookkeeping. A fixed whole-task call cap penalizes long projects with independent phases. Use gate-level limits, cumulatively visible objective history and an explicit renewal decision. Avoid automatic success on exhaustion and automatic task creation as recovery.

The original 12–18-file estimate applies to the bounded-review workstream. Estimate the runtime, supervisor and reporting slices separately before implementation using the named modules and tests. Split any slice that also needs a new backend or telemetry service. Ship phases 1 and 2 even if downstream policy design needs another decision. Initial acceptance is deterministic convergence with maintained coverage. Improvements in cost or throughput are pilot measurements.


## Independent critique history for the review-loop workstream

Round 1 requested revision. Scores in rubric order (assumptions, scope, existing solutions, minimalism, uncertainty) were 1, 5, 4, 4, 3. The critic found a check-then-write lock and a state read before lock acquisition. Phase 1 now requires atomic ownership, reloading state under lock, pre-dispatch reservation, and synchronized first-start/resume tests. Concurrent peer gates are tested independently in phase 4.

Round 2 reviewed the ownership change and its tests. The critic returned PROCEED, composite 4.2 (4, 5, 4, 4, 4). The template checkout enabled only Codex as a peer, so no opposite-CLI opinion was available from this Codex session.

An independent review of the expanded roadmap identified two sequencing issues in phase 6. Worktree and lease replay can start after phase 1. Required-provider preflight consumes the phase 3 resolver. The cheap readiness check runs before the existing lease-taking operator.

## Execution log

- Implemented local template changes for phases 1–7. Runner, policy, permissions and supervisor changes share a gate decision and dispatch evidence. The plan run ledger records review findings, remediation and repository verification. [Run ledger](_runs/review-convergence/state.md)
- Implemented phase 8 opt-in pilot tooling. Harmless downstream trials and their sample sizes are recorded with the migration instructions. Publishing and downstream adoption remain separate maintainer actions. [Downstream pilot](../meta/review-convergence-pilot.md) · [Migration instructions](../migration.md)

## Follow-up — Codex integration and task continuity

The [local continuity run](_runs/codex-task-continuity/state.md) tracks the work introduced in `73a9769`. The downstream dispatch additions in `46d0158` have a separate execution scope. Use template 1.23.1 as the comparison point. In the RedMesh Hub `graybox-fixes` VS Code thread, which loaded 1.19.5, two workers had finished by 15:44 UTC. Their results waited until the owner asked for status at 18:59. An earlier interruption followed an explicit credit limit. Measure these events separately.

**Status after integrating v1.23.2 (2 December 2026).** The release includes the coordinator wait, sibling-progress and terminal-closeout fixes. Hosted CI exercises the deterministic continuity cases. The separate local dispatch work through `201f338` adds sandbox declaration diagnostics, child-owned review attribution and missing-reviewer recovery. Those four local commits are outside the v1.23.2 tag. [Continuity ledger](_runs/codex-task-continuity/state.md) · [Local dispatch execution record](local-subagent-dispatch.md)

| Surface or rollout | Evidence and remaining work |
|---|---|
| Interactive Codex CLI 0.172.0 | Assignment-only passed with the guard on and off. The status interruption passed on the guard-off retry. Both ordinary armed status trials had inconclusive receipt ordering. A staged armed diagnostic passed. Repeat the ordinary armed case with observable delivery before claiming it passed. [Terminal results](_runs/codex-task-continuity/pilot.md) |
| Headless Codex CLI | Explicit resume, unchanged replay, missing-role and model fallback, and a one-slot retry were exercised. Automatic recovery after credit exhaustion and fallback on a client with no role selector remain unverified. [Headless observations](_runs/codex-task-continuity/pilot.md) |
| RedMesh VS Code extension | Run the two-task status scenario on an isolated extension host with the guard enabled and disabled. Record terminal worker delivery and the next coordinator action. The remote CLI bridge provided no extension-host evidence. |
| Downstream product repos | Section E remains the adoption checklist. The disposable CLI fixtures did not exercise PO-005 in its product checkout, the saved-draft journey, or production fleet polling. |

**Acceptance for an active session.** Give the coordinator two independent, harmless tasks. Ask for status between dispatch and worker completion, then send no more messages. Both results must be consumed, checked against their respective acceptance criteria, and closed out within the pilot time limit. A second owner prompt to advance either task fails the run. Repeat with the guard unavailable. If one task genuinely needs the owner, the other must still finish.

### A. Verify what each Codex client actually loads

Start with `at doctor`, `at run-guard status`, the generated project roles and the existing CLI smoke test. Compare an interactive CLI, headless `codex exec` and the VS Code extension separately. Record the client and active plugin versions, trusted project config and hook status where observable, which roles and sandboxes can actually be selected, and whether the client can dispatch, wait for a child and resume. Distinguish installed files from behavior observed inside a running session. Show “unknown” for anything the client does not expose. [CLI smoke test](../../scripts/tests/test-codex-live.sh) · [Codex runtime guide](../../plugins/agents-core/skills/execute-plan/references/runtime-codex.md)

Have a worker probe which identity an armed parent and its Stop hook share, including after resume and with two sessions in the same checkout. Exercise delegated arming end to end. An authorized execution worker must arm the intended coordinator, the child's own stop must leave the parent running, and another session's marker must remain untouched. The template currently recognizes `CODEX_SESSION_ID`. Add an identity source only after observing the match on that client. For a stale plugin, missing role, untrusted hook or unavailable guard, report the affected feature and a specific recovery step. Preserve downstream-owned config through setup and update. Reuse existing diagnostics where they already answer the question. [Session resolver](../../plugins/agents-core/lib/lease.py) · [Run guard source](../../plugins/agents-core/hooks/run-guard.sh)

Add two downstream role fixtures. The November RedMesh usage sample used six template roles. At inspection its checkout still lacked `execution-worker.toml`, and its reviewer TOML omitted the current `sandbox_mode` declaration. Today's doctor compares filenames. Test a six-role checkout and a seven-role checkout with the old reviewer. Identify the missing role and the stale permission setting separately. Include a locally customized reviewer that retains read-only permissions. Preserve that customization. After the documented recovery, start a new session and probe the loaded reviewer against a disposable tracked file. An on-disk diagnostic alone cannot establish what an already running client loaded. [Doctor role discovery](../../plugins/agents-core/lib/at.py) · [Generated reviewer](../../plugins/agents-core/codex/agents/reviewer.toml)

### B. Keep every accepted task moving

While the turn is open, answer status as a progress update. For each task give the latest verified result, active worker or next authorized action, and concrete blocker if any. Collect completed workers, release their slots where supported, and advance available work before ending the turn. Keep waiting in-turn if workers are the only outstanding dependency. An out-of-turn wait requires a demonstrated mechanism that wakes this coordinator on this client. The current guard accepts an unsupervised `Run: WAITING` declaration. Check the subsequent parent action in the pilot even when the guard arms successfully. Preserve the guard's bounded fail-open behavior and record when it fires.

Use the existing run state, guard and dispatch records to reconcile simultaneous completions, duplicate or late notifications, compaction, and a re-opened session. A returned result or consumed review round must be counted once. Honor an explicit owner pause or stop. On a hard interruption such as credit exhaustion, resume from the last durable checkpoint when execution is available again. Record whether the client resumed automatically or required a new session. Codex currently rejects `arm --watch`; a process restart or new supervisor backend needs its own demonstrated support. [Execution lifecycle](../../plugins/agents-core/skills/execute-plan/SKILL.md) · [Prior run-guard tests](codex-run-guard.md)

### C. Make worker selection predictable across downstream repos

Apply the seven-role table in the runtime guide to native and scripted dispatch. Exercise discovery with a read-only researcher, design uncertainty with a plan critic, implementation with a writable implementer, tests and authorized bookkeeping with an execution worker, and acceptance with an independent reviewer. Select the security auditor or isolated spec validator when the checkout's policy requires that perspective. Verify actual permissions and parent/child attribution, including temporary validation programs. Record effective role, model and effort where observable.

Test a missing role selector, rejected model, full worker slots and a missing required peer. Prefer a supported role and owner-permitted model that preserve the assignment's permissions and independence. At the slot limit, collect existing results before retrying. If isolation or a required provider is unavailable, keep the affected gate open, record how to resume, and advance other tasks. Compare a strict hub and a solo plan-based checkout using their existing policy and run-state conventions. [Dispatch and policy baseline](../meta/review-convergence-pilot.md)

**Apply the same contract at the other dispatch entry point.** Inspect phases 2 and 3 of `agents-core:spec-workflow`. Its Claude examples request bare role names, and its Codex fallback lets the coordinator implement and review its own change. Update these call sites to select a loaded role and follow the existing compatible-adapter or blocker path. Exercise a small spec task with a missing reviewer after implementation succeeds. Retain the implementation checkpoint and resume only the outstanding review when the role becomes available. Preserve the workflow's existing three-cycle limit. [Spec workflow](../../plugins/agents-core/skills/spec-workflow/SKILL.md)

**Specify what each child sees at launch.** In 42 distinct RedMesh Codex dispatch requests in November, 21 explicitly requested full parent history, including five reviewers and one spec validator. Add short native examples to the runtime guides using the role selector actually exposed by the client. Include the following cases in the dispatch fixtures.

| Assignment | Launch and evidence |
|---|---|
| Independent review of a diff | In Codex request `agent_type="reviewer"` and `fork_turns="none"` where supported. In Claude select the loaded plugin reviewer (observed as `agents-core:reviewer`). Supply the goal, applicable criteria, checkout, revision range and report destination. For an unanchored review withhold the author's reasoning and verdict. |
| Repair after confirmed findings | Give the implementer numbered findings, the actual delta and prior implementation report paths. Exercise the existing fresh Codex repair and same-session Claude continuation paths. Confirm that a repair cannot reuse the previous independent verdict for changed behavior. |
| Blind behavioral validation | Supply only criteria, the public interface and the isolated test area. Check that the child cannot read private source or the implementation report. A fresh chat in a shared readable checkout fails this case. |

Keep requested context mode and observed inheritance separate in the pilot evidence. Use a harmless marker in the coordinator's prior conversation to test fresh context when trace metadata is inconclusive. Record unknown where the client cannot demonstrate the distinction. [Codex runtime guide](../../plugins/agents-core/skills/execute-plan/references/runtime-codex.md) · [Claude runtime guide](../../plugins/agents-core/skills/execute-plan/references/runtime-claude.md)

### D. Verify the integration on the surface being claimed

| Check | Evidence needed |
|---|---|
| Deterministic fixtures in CI | Status during execution, simultaneous and duplicate completions, an unavailable guard, a blocked sibling, explicit stop and restart from a checkpoint. Assert the next action, worker attribution, final state and absence of duplicate dispatches. |
| Opt-in interactive CLI and VS Code pilots | Run the two-task acceptance scenario on each surface with and without a working guard. Record dispatch, owner status request, child completion, parent collection, next action and closeout times. Declare the observation deadline before dispatch. Report owner nudges, completion-to-collection time and outcome per run. |
| Headless CLI | Extend the existing scripted pilot to verify role loading, required checks and unchanged replay. Report interactive status handling and IDE wake behavior from their own runs. |

Add a negative attribution fixture before relying on native pilot counts. At the 1.23.1 baseline a linked Codex child whose only tool event replayed the parent's spawn call passed the active-reviewer check. Preserve tool-call identities when reading rollouts and exclude inherited events. Replay the same parent and child twice. The replay-only reviewer must contribute zero inspections both times. Then add one child-owned read of the fixture and require exactly one credited inspection. An unrelated child or a coordination call alone cannot satisfy that review. Keep raw conversation contents out of the report. [Native trace reader](../../scripts/tests/live/review_trace.py) · [Trace fixtures](../../scripts/tests/test_review_trace.py)

Use disposable checkouts of RedMesh Hub and a solo repo, and retain only sanitized event evidence. Mark any surface without a live run **unverified**. Ship an integration change only for a demonstrated gap. Prefer extending the existing runtime guide, diagnostics, hook or regression fixture over introducing a separate Codex scheduler.

### E. Check the workflow against downstream task histories

Use these cases to judge whether better dispatch preserves useful review and reduces avoidable work. Phases 3 and 5 already delivered required-peer preflight and role-specific scripted sandboxes. Exercise those existing paths during adoption. [Pilot baseline](../meta/review-convergence-pilot.md)

| Downstream observation | Acceptance check |
|---|---|
| RedMesh PO-005 verified several product changes while the broader task remained parked. The same unavailable peer appeared repeatedly in its notes. | Resume a partially completed cross-repo task. The status report identifies each verified product commit and its criteria, the remaining work, and the required gate in the product checkout. Unchanged peer configuration produces one actionable blocker and zero repeat peer dispatches. |
| In Edge Node DPLY-017, phase reviews passed before a final reviewer found that reopening an existing draft lost a saved value. | Exercise a multi-phase user journey with a fixture created before the change. Seed the restore defect, give the final reviewer the user goal and fixture, and verify that the review identifies the lost value even when each phase check passes. |
| The earlier test profile counted 321 test commands run by reviewers. In Infra, one recurring fleet check generated 415 subagent calls. | Have the execution worker run a deterministic check through the existing script and share its revision, exit status and log. Repeat a healthy observation with unchanged inputs and count additional model calls. Expect zero for routine polling. In a fix cycle, run the failing case first, broaden checks when it passes, and preserve the required commit suite. A reviewer can request a targeted check for a specific doubt. |
| A Claude supervisor trial recorded a task as landed after a worker was told to skip required writes. | Replay a refused mandatory operation. Keep its criterion open until there is evidence of completion or an authorized scope change. Verify an independent sibling still finishes. [Supervisor trial](../meta/2026-11-26-supervisor-facts.md) |

For the first downstream comparison, aim for five comparable multi-phase product runs per runtime as they become available. Record task mix, repeated calls on unchanged evidence, confirmed findings, completion-to-collection time, and defects found after internal review passed. Publish the actual sample size and observation period. Use the results to choose the next change. Model rankings and a new Codex supervisor remain separate decisions.

Independent critique of the follow-up before the dispatch additions: PROCEED, 4.6/5. The review identified two cases now covered by the pilot: an execution worker arming the coordinator's guard, and a guard that accepts a waiting declaration without waking the parent.
