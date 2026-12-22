# Runtime: Codex

## Native dispatch

The requesting thread assigns one worker per task action and waits for its result. Named roles
live under `.codex/agents/*.toml`. Verify the loaded role and sandbox before dispatch. When the
launcher has no role selector, pass the role contract and check the actual permissions separately.
A prompt cannot remove a writable shell or establish blind isolation. If the launcher lacks the
required capability, an authorized execution worker can use a compatible scripted adapter. If
that worker is unavailable, return the affected gate and checkpoint.

Record which client is executing the run (interactive CLI, headless CLI or VS Code) and its
version. Have the execution worker check installed plugins and roles with `at doctor --codex`.
Compare that inventory with the running client's dispatch schema, selectable roles and hook
status. Record the loaded plugin version and effective permissions only when observable.
If arming fails and the worker's shell resolves a different version (`command -v at`, `at version`),
retry with the confirmed active plugin's `bin/at` and verify the coordinator's marker.
After a plugin update, start a fresh session and repeat the check. A missing or untrusted
hook leaves the coordinator responsible for waiting in-turn.

Keep the parent session persisted when it must launch children. In the 0.172.0 pilot, an ephemeral
parent failed to create a child. A persisted parent dispatched a child that found the seeded
regression. Ephemeral leaf processes are suitable when they need no children.

| Assignment | Role | Typical effort |
|---|---|---|
| Locate ownership, callers or prior art | researcher, read-only | low, increase for conflicting sources |
| Challenge an uncertain design, dependency or migration | plan-critic, read-only | high |
| Implement one scoped change or repair | implementer, one writable checkout | medium, high for difficult integration |
| Prepare evidence, run checks, commit or close out | execution-worker, named checkout and grant | low to medium |
| Verify criteria, failure paths or a fix delta | reviewer, read-only | high for risk or uncertain behavior |
| Review changed trust boundary | security-auditor, read-only | high |
| Test public behavior from criteria | spec-validator, fresh isolated workspace | medium to high |

Use owner-selected models and the harness's supported efforts; where the owner selected none, take the
model policy's Codex values (`at models resolve <role> --provider codex`, `at models show`). A cheaper routine model is an
option for mechanical tasks. Keep the stronger selected model for ambiguous designs and
consequence-heavy reviews. Record requested and effective role, model, effort and fresh/resumed
status when exposed. Leave unavailable fields unknown. A named role and a different model have
distinct purposes. Independence requires a separate worker with the required inputs.

For an independent diff review, select the loaded reviewer role where supported and explicitly
request fresh history (`fork_turns="none"` on launchers exposing it). Supply the criteria, checkout,
base and reviewed snapshot, evidence paths and report destination. For an unanchored review,
omit prior verdicts and the author's reasoning. If independent context cannot be established,
use the compatible adapter or checkpoint the pending review.

On a rejected model, retry with a supported alternative within the owner's grant. On a full
worker pool, collect finished workers and release their slots where supported; wait for an
active worker before retrying. Keep the same gate and reservation. A missing required role,
sandbox or peer blocks that gate while independent tasks continue. Give scratch validation
programs to a worker under the same permissions as other executable changes.

Dispatch a fresh Codex implementer for repairs. Pass open findings, actual fix delta and previous
implementation report paths. For a blind validator pass only criteria and the public interface,
without inherited conversation or access to the code checkout. A writable worktree alone still
exposes the implementation.

### Translation and documentation tasks

For one checkout with an owner-declared task metadata row `Maintenance scope` of `translation`
or `documentation`, start **every new authorized assignment** from its scoped brief. On
`collaboration.spawn_agent` set `fork_turns="none"` explicitly. Omitting it inherits the parent
conversation on that surface. On another client use its documented fresh-history option. If
unavailable, use the authorized adapter or checkpoint the gate under the capability rule above.

Use the prompt file `at task phase` wrote for the current gate ([briefs.md](briefs.md)). For an implementer, supply the absolute
checkout, exact phase brief and ledger paths, accepted spec and criterion references, file
fence, checks, report path and current base. Pin the reviewed snapshot for review. Preserve
recorded policy decisions and repair reservations. Give each role only its permitted inputs,
including the isolated public interface for a blind validator. Reuse an existing worker only for
a clarification on the same task, role and evidence revision. A repair gets the recorded findings
and fix delta under its existing reservation.

After compaction or handoff, have the execution worker run `at task restore <TASK-ID>` and
follow the returned pointers to the original decisions and evidence. Reconcile any active worker
before a new launch. Missing evidence needs inspection at its source. Historical final-review
evidence leaves the current final gate open. To observe an already authorized scripted phase
check, the execution worker can wait once locally with its repository-relative task file, phase
number, recorded gate ID and full base commit.

```bash
at task wait-check "$task_file" --phase "$phase" --gate "$gate_id" --base "$base_sha" --timeout 220
```

The receipt identifies historical checks at the checked tree. Apply the current review and
authorization gates before advancing. On timeout, report the missing observation.

Audit context outside hooks on a disposable task. Put a harmless marker only in the parent and
a different marker in the brief. Match the launch arguments and child identity to the first
child request. Where the client exposes that request, verify the brief marker is present and
the parent marker absent. Compare its reported input tokens (including cached input) with
the next request after a matched handoff or compaction. Keep unavailable observations unknown.
`codex debug prompt-input "$brief"` can preview startup messages for a synthetic local brief
on clients exposing that command. Its serialized bytes measure preview size. Confirm actual
history and request usage separately from linked provider evidence.

### Accepted maintenance work after a return

The requesting coordinator consumes the native child return. The role Stop hook saves the
worker report. Match the return to its existing task, checkout, gate, revision and worker
identity. Reconcile the report, outstanding reviews, landing and ledger closeout before
recording the task as closed. The generic Stop hook can accept a valid owner-only footer for
one task while an accepted sibling is ready. Check the full set before sending that footer.

At acceptance, retain the owner's explicit list of (supervisor profile, owner, absolute
checkout, task ID), including separately identified external work. Give each owned task one
dispatch authority. On return or resume, check each accepted identity against its original
grant, scope, fenced content and checks before considering available slots. Include other
accepted packs. A serial predecessor holds its own successors. Inspect the state and refusal
for each row. The supervisor's candidate list is capacity-limited. Recheck a dependency after
landing, on the next verified watcher pass when applicable. Retain refusal backoff, repair
reservations and open owner questions.

For watcher-owned tasks observe the existing worker. For a reservation without acknowledgement,
preserve the reservation in the run ledger and record an unknown outcome until the original
worker or receipt can be matched. The generic watcher can discard an expired starting row.
A repeated return, a competing watcher or an expired timer cannot establish launch failure.
Automatic native maintenance dispatch still needs a separately verified isolation boundary
and authorization. Until then, record ready work and the missing dispatch prerequisite.
Keep the generic watcher and any new provider sessions out of this native return path.

After reconciling, atomically replace the owner's named local observation file (write a
temporary sibling and rename it). Use one coordinator writer. On resume recover the accepted
identities from the original owner grant. Use this JSON format.

| Field | Observation |
|---|---|
| `schema_version` | Integer `1`. |
| `profile`, `owner`, `checkout` | Identity of the coordinating profile, owner and absolute checkout. Use checkout paths without `..` components throughout the observation. |
| `observed_at`, `valid_until` | ISO 8601 instants with offsets. Stamp the actual reconciliation and its freshness deadline. An expiration proves no wake. |
| `accepted` | One object per original identity, each with `profile`, `owner`, `checkout` and `task`. |
| `rows` | Every accepted identity with `state` (`ready`, `running`, `closed`, `held` or `unknown`), `reason` and `wake` strings. For external work retain its true identity, `unknown`, `externally owned`, `unknown`. |

For each hold give the specific dependency, owner question ID, repair limit, capacity,
resource or verified external wait. Include the responsible worker, timer or event and when
it will wake the coordinator. Record missing evidence or a missing wake explicitly. Surface
each blocking owner question once per answer ID. Render its text on one printable line,
using the question ID as its label when no visible text remains. Keep the answer ID in the
wake. Complete only when every owned task has verified closeout. When every remaining owned
task has a specific hold, report waiting and resumable. For unknown evidence keep the set open. Stay in the active wait when supported.
Answer status from the saved observation using
`at sup status --profile PROFILE --maintenance-snapshot FILE`; preserve its observation time
and continue any already authorized work.

## Scripted driver

The delegated execution worker may run `at task run <TASK-ID> --harness codex`. Each reviewer uses
a read-only permission profile with one per-run scratch directory (`--sandbox read-only` on a CLI without profiles). Implementers use `workspace-write`. The driver persists returned reports.
Models and efforts default to the model policy. A Codex dispatch names a cyber access program only when
the policy sets `codex_cyber`; the shipped policy sets none.
The runtime keeps its ordinary hook-trust rules. Review new hook definitions through `/hooks`
when updating installed plugins. Expired trust must be resolved before depending on those hooks.

For a required blind gate on Linux, `--public-interface /absolute/path/to/exported-cli` supplies
an owner-approved standalone ELF executable. The worker verifies that Codex can write to a fresh
test directory while the checkout and a private sibling are unreadable. A new validator session
receives only the copied public binary, criteria and a writable test area. The driver reruns the retained Python unittest entry point `tests/test_acceptance.py` against a pristine copy of the binary in a clean sandbox with the same permissions. Missing, empty or failing tests invalidate a claimed pass. Other public interfaces
need an independently isolated native test host. The driver reports a preflight blocker where
the selected surface cannot supply that capability.

## Peer and resume

Use the code checkout and `--from codex` to resolve the peer. Required-provider preflight runs
before model dispatch. If the only locally enabled peer is Codex, a fresh read-only Codex session
stands in as a self-peer. It satisfies the generic `peer` provider only: a policy that names `claude`
stays blocked. Preserve that blocker and the checkpoint. After compaction or a hard
interruption such as a credit limit, have an execution worker reconcile every accepted task
against its existing rows, dispatch identities, returned reports and consumed reservations.
Collect any finished result once and continue from the first outstanding action. Resume with
the same effective policy. Record whether the client resumed automatically or a new session
was needed. Codex lacks the `arm --watch` watchdog.

On clients where the execution worker inherits the coordinator's `CODEX_SESSION_ID`, use
`at run-guard arm` with that inherited identity. Confirm the marker identifies the coordinator
before relying on its Stop hook. If the identity is missing or ambiguous, report the limitation
and keep waiting in the open turn. On explicit owner pause or stop, checkpoint outstanding
workers and have the authorized execution worker disarm the guard. Re-arm on owner resume.

## Optional native usage evidence

For a documentation or translation run in one checkout, give an already authorized native
assignment a unique usage name. The execution worker can get that name with the command below.
Use the printed value as the native launcher's structured `task_name`. Increment the attempt
for each fresh assignment with the same task, gate and role. Keep the requested role separate
from the role recorded by the provider.

```bash
at task native-usage name LOC-001 --gate phase-1 --role implementer --attempt 1
```

After the result returns, record its link. Use the actual root coordinator UUID and the date
of that root's rollout. The launcher's displayed nickname or agent path can be sufficient for
its own wait operation. The receipt command derives the child's provider UUID from the
coordinator's named call and successful start, then checks the child's own session metadata.
An available child UUID can also be checked with `--child UUID`. A nickname cannot supply a
missing UUID or replace absent provider evidence.

```bash
at task native-usage record LOC-001 --gate phase-1 --role implementer --attempt 1 \
    --parent "$coordinator_uuid" --parent-date "$rollout_date"
at doctor --usage LOC-001
at task report --usage LOC-001
at task native-usage shared LOC-001 LOC-002
```

Recording writes an immutable metadata receipt under the task run's `native-usage/`. It requires
a matching typed launch, completion, parent/child IDs, agent path and checkout. Receipts store
a digest of the launch call ID. Reports recheck those links against local provider records.
A conflicting child delivery makes the initial assignment's usage unknown.

Pass related task IDs together to `at task report --usage` and `at task native-usage shared`.
Both commands reconcile identified responses across the named tasks. The shared command reports
remaining coordinator responses after subtracting verified scripted allocations for that group.
These responses can include other chat. Allocations outside the named tasks are unknown.
Provider charges, unrecorded assignments and incomplete lineage remain unknown.
