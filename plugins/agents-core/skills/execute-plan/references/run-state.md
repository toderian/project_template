# Run state: `docs/tasks_manager/_runs/<TASK-ID>/`

The run directory is the orchestrator's memory. It is committed with each phase commit (except
`diff.patch`, which the seed `.gitignore` block ignores because it is regenerable), so any session on
any machine can resume. `agents-tasks:complete-task` copies its `Ruling:` lines into the completion
summary and removes the directory. The scripted driver (`at task run`) writes the same files:
[scripted-driver.md](scripted-driver.md).

## Layout

```text
docs/tasks_manager/_runs/<TASK-ID>/
  state.md                 resume map; maintained by the designated execution worker; keep under 60 lines
  lock                     `<pid> <host> <started>` while `at task run` holds the run; git-ignored
  phase-N/brief.md         `at task phase start` (or `at task brief`), plus the orchestrator notes
  phase-N/prompt-*.md      the dispatch prompts `at task phase` writes ([briefs.md](briefs.md))
  phase-N/report.md        the implementer's report; a fix round appends a `## Fix round R` section
  phase-N/implementer-runs counted `at peer run --role implementer` runs for the phase (cap 4)
  phase-N/diff.patch       git diff <BASE> -- <scope fence>; the reviewers' input (git-ignored)
  phase-N/size.md          `at task size --phase N`: lines per file before/after, code/test/docs split, Flagged:
  phase-N/size-fix-R.md    `at task size --phase N --fix R`: what fix round R alone changed
  phase-N/review.md        Stage: both reviewer reply (a small phase, or small mode)
  phase-N/review-spec.md, review-quality.md   large mode, a phase that is not small
  phase-N/review-security.md   security-auditor, only when the phase touched an external boundary
  phase-N/findings-R.md    numbered blocking findings handed to fix round R
  phase-N/followups.md     findings that do not block; filed as tasks or inbox ideas at closeout, never fixed
                           mid-run. final/followups.md: the same for the final review
  phase-N/re-review-R[-security].md   scoped re-review after fix round R
  validation.md            the spec-validator run over all acceptance criteria, with its fault-injection probes
  size.md, final/diff.patch   `at task size --final --patch`: the whole run's size, the PR-size input
  final-review-2.md        the unanchored whole-task review; final-findings.md if a fix wave ran
  final-review-1.md        the anchored final review, only when no peer is enabled
  final-review-simplicity.md   only when the task or plan asks for it
  architecture-review-peer.md, final-review-peer.md, verify-peer.md
                           replies saved by `at peer run`, only where the checkout enabled peer checks; the outcome is a
                           `Note: peer …` line in state.md;
                           `final-review-peer.md` is mandatory when the code checkout is `required`
```

Reviewer and implementer replies are saved by the stop hook to the dispatch prompt's `Report:` path (contract:
`agents-core:subagent-protocol`).

## `state.md` format (hand-written runs)

`at task run-state init` writes it; edit rows with
`at task run-state set <TASK-ID> --phase N --status S [--commit SHA] [--verdict V] [--note TEXT] [--line 'Ruling: ...']`
(refuses a missing row or a value the check would reject); read with `at task run-state show`; validate with
`at task run-state check`. Task-file edits: `at task log <TASK-ID> TEXT` appends an execution-log entry,
`at task tick <TASK-ID> --phase N|--acceptance [--criterion K]` ticks boxes.

```markdown
---
task: EGM-012
task_file: docs/tasks_manager/_todos/EGM-012-F_example.md
runtime: claude | codex | inline
mode: small | normal | risky
mode_reason: Design section
base_rev: a1b2c3d
branch: master
work_mode: default-branch | same-branch | task-branch | read-only | ask
autonomy: L0 | L1 | L2 | L3
code_repo: ../edge_node         # optional: checkout holding the code diff
implementer: codex              # optional, owner's request only: the other CLI implements
current_phase: 2
updated: 2026-09-15T14:02:00
---
# Run ledger — EGM-012

| Phase | Status | Attempt | Spec | Quality | Security | Open | Commit | Agent |
|---|---|---|---|---|---|---|---|---|
| 1 | committed | 1 | PASS | PASS | n/a | 0 | 9f8e7d6 | — |
| 2 | fixing | 2 | FAIL | PASS | PASS | 1 | — | agent-3f1c |

Phase 1: BASE a1b2c3d; complete (commit 9f8e7d6, review clean)
Phase 2: BASE 9f8e7d6; fix round 1/3 (2 addressed, 1 open: validator ignores empty payload)
Ruling: empty-payload check — accepted as-is, phase 3 owns payload validation — cost if wrong: one extra 400 path
Decision: stuck job blocks the baseline scan — hard-stopped it — why: inside the authorised lab scope — cost if wrong: one lost partial scan
Interface: SessionValidator.validate(token) -> Result[Session, SessionError]  (phase 1, for later phases)
Note: e2e is N/A for this repo (no browser harness); recorded in the task file
```

What `at task run-state check` enforces:

- Frontmatter keys `task`, `task_file`, `runtime`, `base_rev`, `branch`, `work_mode`, `autonomy`, `current_phase`,
  `updated`. `runtime` is `claude`, `codex` or `inline`. `mode` is the review tier (`small` | `normal` | `risky`;
  `large` is the old name of `risky`) with its `mode_reason`; a hand-run file without them is a large run.
- `code_repo` (path relative to this checkout, or absolute) names the checkout that holds the code diff when it is
  not the one holding `_runs/`. `at task run-state check <TASK-ID> --final` (run before closeout) fails when a row
  is `committed`, `final-review-peer.md` is missing and `git config agents.peerRequired` is true in that checkout
  (`warn` and unset never fail it).
- One table row per `#### Phase` heading in the task file, numbered like the ledger's `n/m`.
- `Status` is one of `pending | implementing | reviewing | fixing | committed | blocked | parked`.
- `Spec`, `Quality`, `Security` cells are `—` (not run yet), `n/a`, `PASS` or `FAIL`; a `Stage: both` verdict
  fills both `Spec` and `Quality`.
- A `committed` row has a SHA in `Commit`, and every SHA must exist in the repository.
- Free lines after the table start with `Phase N:`, `Ruling:`, `Decision:`, `Interface:`, `Note:` or a merge line
  below. `Ruling:` closes a review finding; `Decision:` records a choice you made where you would otherwise have
  asked the owner (`<question> — <chosen> — why: … — cost if wrong: …`); a dropped step (step 5.12,
  [revalidate.md](revalidate.md)) uses `Decision: drop <step> — dropped — why: <outcome> covered by <evidence> —
  cost if wrong: …`.
- Parked rows: a `Note: parked: <question>` (or the driver's `Note: parked phase N: <why>`) may carry its class as
  the first word after the colon: `decide:` is a decision the run's autonomy level lets it take, `owner-only:` one
  only the owner takes. A phase parked at its repair cap is `decide` while its blocking count reaches a new minimum and the cap
  is under the repair ceiling, else `owner-only`. This class is the driver's label, not a verdict on the findings:
  when none is owner-only, record a `Ruling:`, file follow-ups and continue. At level `decide` or `full` the run guard refuses
  `Run: BLOCKED owner-only: …` while a `decide` park is open: decide those first. A note with no class is not a
  `decide` park: the run guard does not list it and it never holds back an owner-only stop.
- Merge lines: `PR: <url>` (written when you open a PR, hub PRs included; `at pr merge` merges only a listed PR),
  `Verified: PASS <ISO time>` (a plan without the ledger, once verify passes), and the lines `at pr` writes
  itself: `Merge pending: <url> <branch> <gate>`, `Merged: <url> <sha> <time> [grant=<scope>]` and
  `Stack: <branch> <url> <base branch> <base sha>`.
- `Agent` holds the worker id where the runtime exposes one; leave `—` when unavailable. The driver writes `waits`
  there for a row it parked only because a dependency is not committed: such a row reruns by itself once the
  dependency commits; clear the cell and it needs `--retry-blocked` like a row parked for its own reason.

`Open` is the count of findings not yet fixed or ruled. `Attempt` counts implementer dispatches for the phase
including fix rounds.

## Run guard

`at run-guard arm --coordinator <TASK-ID|state.md>...` lets the execution worker arm the requesting
session for direct task execution. A plain `arm` keeps the ordinary run guard. Both write a marker outside the repo
(`~/.local/state/agents-template/run-guard/<session id>`): the targets, plus `meta` lines (`pid`,
`cwd`, `armed`). While a guarded task is still in `_todos/`, or a guarded `state.md` has a row that is
not `committed`, the plugin's Stop hook (`run-guard.sh`) ends a turn only on a `Run: WAITING …` or
`Run: BLOCKED owner-only: <class>: <item> | reply: <answer>` line (typed reasons below). Unsupervised Codex returns a `WAITING` stop to the
open turn because it has no verified wake. A supervised session (`AGENTS_SUPERVISOR` set) past its context budget may also
end on `Run: HANDOFF` as its last line, which records `kind=HANDOFF` and has the supervisor start a fresh
session that resumes from `state.md`; only after the supervisor sent it a context budget note (which the
`sup-note.sh` PostToolUse hook shows after its next Bash call), else the stop is sent back. An
unsupervised session past `git config agents.contextBudget` (default 150000 tokens only without a repo
`autoCompactWindow`, 0 = off) is held by
the `context-guard.sh` Bash hook: after a `git commit` it writes `<session id>.ctx` and tells the session
to finish the phase and hand off or compact; while `.ctx` exists it re-checks before `at task brief` or a
Write or Edit of a `phase-*/brief.md`, clears `.ctx` once context is under budget, and otherwise adds a note (with `git config agents.contextGuard strict`, refuses the brief);
`Run: HANDOFF` as
the last line is let through as `kind=HANDOFF`, with the owner notified to clear the session and start
`agents-core:execute-plan <ids>` again. The `--watch` watchdog never restarts a `HANDOFF` stop. It never touches another session and lets the stop through after five
sent-backs in a row, or when all that is left open is a state file that no longer exists
(`kind=GAVE_UP`). At every stop it lets through it writes `<session id>.status` (`last_stop`,
`kind` = WAITING, BLOCKED, GAVE_UP, EMPTY, DONE or HANDOFF, `text`, `transcript`, `mode`); when nothing is open
it writes `kind=DONE` and the marker is inactive until a new `arm`. After a compaction or a resume,
the `run-guard-remind.sh` SessionStart hook prints the open tasks and the first open row, so the run
is picked up from `state.md`. `at run-guard status` shows the targets and the status; `at run-guard
disarm` removes all of the session's files, and so does the 14-day prune. When it lets a stop through
as `BLOCKED`, `GAVE_UP`, `EMPTY` or `DONE` (or `HANDOFF` while no supervisor watcher is alive), the hook also runs `at notify` (detached, so it never
delays or changes the stop), which calls the owner's `agents.notifyCommand` / `AGENTS_NOTIFY_CMD`:
a program run without a shell, the title as its last argument, body on stdin, once per event (`<session id>.sent/<key>`).
A `WAITING` stop with `Needs you: <question>` on the line above its `Run:` line also notifies, kind `ASK`,
once per distinct question (key `ask-<cksum>`); the stop and `.status` stay `WAITING`, and a supervised
session asks through `at sup ask` instead. The line stays in every message until the owner answers.

Typed `BLOCKED` reasons. A merge is never a stop, in any run: `Run: BLOCKED merge: …`, or a `BLOCKED`
naming a PR url, is sent back (counted like any send-back) with "run `at pr merge`; if it refuses,
the owner is notified; stack the next work with `at pr stack <url>` and continue". Every unsupervised armed
run, with or without an `### Unattended run` section or a grant, lets `BLOCKED` through only as
`Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`, `<answer>` being what the owner should answer.
The part before `|` is one of:

- `<class>: <item>` for a default class: `scope`, `acceptance`, `security`, `money`, `legal`, `data-loss`,
  `release`, `deploy`, `credentials`, `external`;
- a whole item of the task's `Owner only:` line (a child task without the section inherits its parent's; the
  generic "anything that loses data or evidence" takes `data-loss: <path or command>`);
- a tool owner act: `provider login`, `peer disable`, `token budget`; `review cap` only when a guarded state
  file holds a `Note: review cap reached:` line; `new gate` only at level `strict`.

A line without `| reply:` is sent back once. A line that names a push or PR the git rules allow is sent back
with the push command. At level `decide` or `full` an owner item is also sent back while a `decide:` park is
open. Anything else is sent back with the accepted form; the five-send-back cap still lets a real stop the line
misses through. A supervised worker (`AGENTS_SUPERVISOR`) needs no `| reply:`: below level `decide` any reason
stops it; at `decide` it takes a whole item of the `Owner only:` line, optionally `: details`, with no class prefix
(without that line, of the default line, whose items are the class names), a
tool owner act or `data-loss:`; at `full` only tool owner acts and `data-loss:`. A slow or failing matcher fails open. A task target whose rows are all
`committed` and whose Execution log has an `Awaiting merge: <url>` line for each unmerged PR is finished. When
nothing is open the `DONE` notice
lists every such PR ("N merges wait for you: …").

`at run-guard arm --watch [--allow-bypass] [--budget-usd 4] [--max-resumes 4] [--interval 600]
[--idle 90] [--until HH:MM] <targets>` also starts a detached watchdog (`at run-guard watch`, one per
session: `<session id>.watch` holds its pid, `<session id>.watch.log` its capped log; the marker gets a
`meta watch` line). What the watchdog must remember is one record, `<session id>.watch.state`: the
restart caps of the first `arm --watch` (`--max-resumes`, `--budget-usd`, `--allow-bypass`), the restarts
used, the pid of a running restart, the last permission mode seen, and the events already sent.
`--until`, `--idle`, `--interval` and `--pause` belong to each watcher alone. Any re-arm keeps a live
watcher and its caps as they are; `arm --watch` with a dead one starts a watcher that continues from the
record, and its flags can only lower the recorded caps (`--allow-bypass` is never added later; a merge
that leaves less than 0.01 USD per restart refuses to start). `arm --watch` prints the restarts left, and
warns at zero that the watcher only reports. To change the caps or start a new count: `at run-guard
disarm`, then `arm --watch`. Only `disarm` and "finished" remove the record; a record that cannot be
read or is out of range counts as damaged and leaves no restarts.

Each tick it reads the marker and `.status`. "Finished" needs evidence: the marker holds a target and
every target could be read; then `DONE` or nothing open notifies "finished" (the hook's event key, so
the owner gets one message), runs `at task report` for every task whose run state still exists (a
closed-out run keeps its committed report; a failed report is notified), and exits. An unreadable
target, or a state file without a row, is looked at again and notified as "idle" after the idle limit.
`BLOCKED`: it notifies and never restarts, while no guarded file changed after that stop; once one
did, the status is stale and the session counts as working. A live session
(the `meta pid` is a running claude process), or a restart still running, is never restarted: after
`GAVE_UP`, `EMPTY` or `--idle` minutes without a target change it notifies "idle" once, and the
in-session heartbeat owns the waking. A dead session with work open is restarted with `claude --resume
<id> -p "<fixed prompt>"` in the marker's `cwd`, after a pause that doubles each time, at most
`--max-resumes` times in all, each with `--max-budget-usd` = budget / max-resumes (floored to cents);
then it notifies "gave up" and exits. Before every restart it re-reads each open task file: the
`Execution` cell must hold `unattended` and every `Watch:` line of its `### Unattended run` section
must say `on` (at least one, and no other value); a marker
without a task is never restarted. The permission mode is the one in `.status`, else the last one
recorded, else `default`, and must be `default`, `acceptEdits` or `plan`; `bypassPermissions` needs
both `--allow-bypass` on the first arm and an `allow bypass` line in every open task's section.
Anything refused is notified (`refused-<reason>`) and ends the watcher, as do `--until` and `disarm`.
The watcher's own events (idle, restarted, gave up, refused) are sent without an event key, so
nothing in `.sent/` can silence them. Idle and restarted are deduped by the record; gave up and
refused end the watcher and are never deduped, so each watcher that ends for that reason says so.

Limits. Liveness is the recorded `meta pid` (and the restart the watcher started): an owner who
resumes a dead session by hand should `at run-guard disarm` first, or the watchdog may restart it a
second time. The caps guard against a run that loops by accident, not against a session that sets out
to defeat them: the watched session can run `at run-guard disarm` and then `arm --watch` with new caps,
and it can start `claude` itself. This is accepted; nothing here defends against it.

## Resume

A resumed run starts from the file, not from memory:

1. Read `state.md`. Run `at task run-state check <TASK-ID>`; fix the file before continuing if it fails.
2. For every `committed` row, confirm the SHA with `git cat-file -e <sha>^{commit}` and that the phase
   checkboxes in the task file are ticked. A missing commit means the branch moved: stop and ask.
3. Re-read every `Ruling:` and `Interface:` line; they go into the next brief's orchestrator notes. The
   last `Note: handoff:` line (a session that passed its context budget) names where to pick up.
4. If `lock` exists and names a live process on this host, another run is in progress: stop.
   A dead pid is a stale lock from an aborted run; delete it and continue.
5. Match every outstanding dispatch with its worker, current status, returned report and gate
   reservation. Collect a completed result once or wait for a live worker. If its status is
   unknown, establish whether a writer still owns the checkout before assigning another one.
6. For a confirmed interrupted worker, inspect `git status --short` and the scoped delta.
   Have a worker finish or repair partial work and verify the criterion before submitting it
   for review. Preserve existing changes unless the owner authorizes discarding them.
   Continue each task at its first open row:
   - `pending` → step 5 from the brief.
   - `implementing` → collect a finished worker or wait for an active one. If its result was
     lost, inspect its checkout and existing reports before deciding which work remains.
   - `reviewing` / `fixing` → reconcile current diff, gate evidence and repair reservation.
     Dispatch only outstanding checks or an authorized outstanding repair.
   - `blocked` / `parked` → check the recorded dependency or owner decision; resume when
     resolved and advance independent tasks meanwhile.
7. Arm the run guard again: the marker belongs to the session that wrote it.
8. Set `runtime:` to the runtime you detected now — it may differ from the session that started the run.

## Without agents-tasks

For `docs/_plans/<slug>.md` or a pasted plan in a repo without the task ledger, keep the same loop
with the run directory at `docs/_plans/_runs/<slug>/` and write the files by hand:

- `brief.md`: the phase heading and body, the plan's acceptance criteria and checks, the same
  `## Orchestrator notes` and `## Report contract` sections `at task brief` would emit.
- `state.md`: the format above, `task_file` pointing at the plan.
- Phase numbering follows the plan's `## Phase N:` / `#### Phase N:` headings in order.

For a coordinator-armed standalone plan, the execution worker appends the output of `at run-guard plan-receipt <state.md>` after final review and acceptance, as its last ledger write. This dated receipt binds the plan and ledger contents. An unchanged resume retains the receipt. Changed inputs require fresh closeout. Add `--expect-commit` when the owner requires the final ledger in Git. That receipt stays open until the ledger bytes and index match HEAD. Omit the option for an authorized local-only ledger. The command records the worker's result and does not run the checks. Plain manually armed state files retain the phase-row check.

`at ledger check` does not know this directory. Retain the plan and its final state for resume and verification.
