# Run state: `docs/tasks_manager/_runs/<TASK-ID>/`

The run directory is the orchestrator's memory. It is committed with each phase commit (except
`diff.patch`, which the seed `.gitignore` block ignores because it is regenerable), so any session on
any machine can resume. `agents-tasks:complete-task` copies its `Ruling:` lines into the completion
summary and removes the directory.

## Layout

```text
docs/tasks_manager/_runs/<TASK-ID>/
  state.md                 resume map; maintained by the designated execution worker; keep under 60 lines
  lock                     `<pid> <host> <started>` while `at task run` (or an orchestrator that
                           chooses to) holds the run; git-ignored
  phase-N/brief.md         at task brief <TASK-ID> --phase N, plus the orchestrator notes you append
  phase-N/report.md        implementer's full report: its reply, saved by the stop hook (`at task run`: the
                           implementer writes it and replies in ≤ 15 lines); report-fix-R.md per fix round R
  phase-N/implementer-runs counted `at peer run --role implementer` runs for the phase (cap 4)
  phase-N/diff.patch       git diff <BASE> -- <scope fence>; the reviewers' input (git-ignored)
  phase-N/size.md          at task size <TASK-ID> --phase N: lines per file before/after, code/test/docs split,
                           Flagged:. Size files are committed with the run directory (evidence; diff.patch is not)
  phase-N/size-fix-R.md    at task size <TASK-ID> --phase N --fix R: what fix round R alone changed
  phase-N/review.md        a small phase (either mode) or small mode: the Stage: both reviewer's reply (the stop hook saves it)
  phase-N/review-2.md      small mode, a phase that is not small: the second reviewer's reply
  phase-N/review-spec.md   large mode, a phase that is not small: reviewer reply, Stage: spec (reviewers are read-only)
  phase-N/review-quality.md large mode, a phase that is not small: reviewer reply, Stage: quality
  phase-N/review-security.md security-auditor reply, only when the phase touched auth, input parsing, secrets or an external boundary
  phase-N/findings-R.md    numbered blocking findings handed to fix round R
  phase-N/followups.md     findings that do not block (not critical, or origin adjacent / pre-existing); filed as
                           tasks or inbox ideas at closeout, never fixed mid-run. final/followups.md: the same for
                           the final review
  phase-N/re-review-R[-security].md scoped re-review reply after fix round R (findings and fix diff only)
  validation.md            optional spec-validator run over all acceptance criteria (step 6)
  size.md                  at task size <TASK-ID> --final: the whole run's size, the PR-size input
  final-review-2.md        the unanchored whole-task review (step 7); final-findings.md if a fix wave ran
  final-review-1.md        the anchored final review, only when no peer is enabled
  final-review-simplicity.md the Stage: simplicity review, only when the task or plan asks for it
  architecture-review-peer.md, final-review-peer.md, verify-peer.md
                           replies saved by `at peer run` (the other agent CLI), only where the
                           checkout enabled peer checks; the outcome is a `Note: peer ...` line in state.md.
                           `final-review-peer.md` is mandatory when the code checkout is `required`
```

## `state.md` format

Written by `at task run-state init`, edited with `at task run-state set <TASK-ID> --phase N --status S [--commit SHA]
[--verdict V] [--note TEXT] [--line 'Ruling: ...']` (refuses a missing row or a value the check would reject), read
with `at task run-state show <TASK-ID>` and validated by `at task run-state check`. Task-file edits:
`at task log <TASK-ID> TEXT` appends an execution-log entry; `at task tick <TASK-ID> --phase N|--acceptance
[--criterion K]` ticks boxes. The format:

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
code_repo: ../edge_node         # optional: checkout holding the code diff; default: this checkout
implementer: codex              # optional, owner's request only: the other CLI implements (at peer run --role implementer)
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

Rules the validator enforces:

- Frontmatter keys: `task`, `task_file`, `runtime`, `base_rev`, `branch`, `work_mode`, `autonomy`,
  `current_phase`, `updated`. `runtime` is `claude`, `codex` or `inline`. `mode` (the review tier: `small` |
  `normal` | `risky`; `large` is the old name of `risky`) and `mode_reason` are written by the execution
  worker; a hand-run file without them is a large run.
- `code_repo` (optional, path relative to this checkout or absolute) names the checkout that holds the
  code diff when it is not the one holding `_runs/`. `at task run-state check <TASK-ID> --final` (run at
  the end, before closeout) fails when a row is `committed`, `final-review-peer.md` is missing and
  `git config agents.peerRequired` is true in that checkout (`warn` and unset never fail it). Without
  `--final` the check never asks for it.
- One table row per `#### Phase` heading in the task file, numbered like the ledger's `n/m`.
- `Status` is one of `pending | implementing | reviewing | fixing | committed | blocked | parked`.
- `Spec`, `Quality`, `Security` cells are `—` (not run yet), `n/a`, `PASS` or `FAIL`. A `Stage: both`
  reviewer's verdict fills both `Spec` and `Quality`.
- A `committed` row has a SHA in `Commit`, and every SHA must exist in the repository.
- Free lines after the table start with `Phase N:`, `Ruling:`, `Decision:`, `Interface:`, `Note:`, or
  one of the merge lines below. Nothing else. `Ruling:` closes a review finding; `Decision:` records a choice you made where you
  would otherwise have asked the owner (`<question> — <chosen> — why: … — cost if wrong: …`).
  A dropped step (step 5.12, [revalidate.md](revalidate.md)) uses the same shape:
  `Decision: drop <step> — dropped — why: <outcome> covered by <evidence> — cost if wrong: …`.
- Parked rows: a `Note: parked: <question>` (or the driver's `Note: parked phase N: <why>`) may carry its class
  as the first word after the colon: `Note: parked: decide: <question>` is a decision the run's autonomy level lets
  it take, `Note: parked: owner-only: <item>` one only the owner takes; the phase form is
  `Note: parked phase N: decide: <why>`. A phase parked at its repair cap is `decide` (the coordinator or the
  supervisor can extend it) while its blocking findings shrink and the cap is under the repair ceiling, else
  `owner-only`. At level `decide` or `full` the run guard refuses `Run: BLOCKED owner-only: …` while a
  `decide` park is open (its row, or with no phase any row, `parked` or `blocked`): decide those first. A note with
  no class reads as before.
- Merge lines: `PR: <url>` (written when you open a PR, hub PRs included; `at pr merge` merges only a
  listed PR), `Verified: PASS <ISO time>` (a plan without the ledger, once verify passes), and the
  lines `at pr` writes itself: `Merge pending: <url> <branch> <gate>` (a code PR that waits for the
  owner), `Merged: <url> <sha> <time> [grant=<scope>]` and `Stack: <branch> <url> <base branch> <base sha>`.
- `Agent` holds the worker id where the runtime exposes one. Use it to match a returned result
  or query a live worker where supported. Leave `—` when unavailable.
  The scripted driver writes `waits` there for a row it parked only because a dependency is not
  committed: such a row reruns by itself once the dependency commits; clear the cell and it needs
  `--retry-blocked` like a row parked for its own reason.

`Open` is the count of findings not yet fixed or ruled. `Attempt` counts implementer dispatches for
the phase including fix rounds.

## Run guard

`at run-guard arm --coordinator <TASK-ID|state.md>...` lets the execution worker arm the requesting
session for direct task execution. A plain `arm` keeps the ordinary run guard. Both write a marker outside the repo
(`~/.local/state/agents-template/run-guard/<session id>`): the targets, plus `meta` lines (`pid`,
`cwd`, `armed`). While a guarded task is still in `_todos/`, or a guarded `state.md` has a row that is
not `committed`, the plugin's Stop hook (`run-guard.sh`) ends a turn only on a `Run: WAITING …` or
`Run: BLOCKED …` line (typed reasons below). Unsupervised Codex returns a `WAITING` stop to the
open turn because it has no verified wake. A supervised session (`AGENTS_SUPERVISOR` set) past its context budget may also
end on `Run: HANDOFF` as its last line, which records `kind=HANDOFF` and has the supervisor start a fresh
session that resumes from `state.md`; only after the supervisor sent it a context budget note (which the
`sup-note.sh` PostToolUse hook shows after its next Bash call), else the stop is sent back. An
unsupervised session past `git config agents.contextBudget` (default 150000 tokens only without a repo
`autoCompactWindow`, 0 = off) is held by
the `context-guard.sh` Bash hook: after a `git commit` it writes `<session id>.ctx` and tells the session
to finish the phase and hand off or compact; while `.ctx` exists it re-checks before `at task brief` or a
Write or Edit of a `phase-*/brief.md`, clears `.ctx` once context is under budget, and otherwise refuses the brief;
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
the owner is notified; stack the next work with `at pr stack <url>` and continue". A run is strict
when an armed task (or the plan named by a `state.md` target's `task_file:`) has an
`### Unattended run` section, or `at grant show <TASK-ID>` reports a grant record. A strict run lets
`BLOCKED` through only as `Run: BLOCKED owner-only: <item>`, where `at grant check owner-only` finds
the item whole in that section's `Owner only:` line (the `agents-core:unattended-run` default line
when the task names none; the generic "anything that loses data or
evidence" takes `owner-only: data-loss: <path or command>`). Anything else is sent back with "decide
it inside `Authorised`/`Defaults`, add a `Decision:` line, continue"; the five-send-back cap still
lets a real stop the line misses through. `Run: BLOCKED owner: <text>` stays valid for a run with
no section and no grant. A supervised worker gets no strict check here. An unreadable task file, or an
`at` that times out (5 s `timeout`) or is missing, fails open. A task target whose rows are all
`committed`, whose `state.md` holds a `Merge pending:` PR with no `Merged:` line, and whose task file
has the `Awaiting merge:` line closeout writes, is finished. When nothing is open the `DONE` notice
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

## Scripted driver

`at task run <TASK-ID>... [--harness claude|codex|oc-glm] [--mode small|normal|risky|auto] [--phase N] [--check CMD]... [--security]
[--model M] [--strong-model M] [--effort E] [--strong-effort E] [--max-rounds 3] [--timeout 1800] [--budget-usd 5] [--no-commit]
[--no-final-review] [--lanes N] [--retry-blocked] [--at-review-cap park|continue] [--force-unlock] [--dry-run]` executes this loop without an orchestrating session: it writes the same files, one
process per dispatch, and commits each phase (`feat: <ID> phase N — <title>`), leaving `state.md`
dirty until the next phase's commit sweeps it in and committing the last one as
`chore: <ID> run state`.

For a new, single-checkout translation task, the owner can commit this row in the task's metadata table before starting the scripted driver:

```markdown
| Maintenance providers | translation codex/claude |
```

Use `documentation codex/claude` for ordinary user guides or tutorials. Each phase needs explicit repo-relative files on its `Files:` line. The selected profile accepts these content conventions:

- Documentation uses UTF-8 Markdown directly under `docs/guides/` or `docs/tutorials/`, for example `docs/guides/getting-started.md`. Use a lowercase hyphenated filename and start with a level-one heading. Control-plane names, front matter and active template directives fall outside this convention.
- Translation uses a flat JSON object of message keys and string values, directly under `locales/`, `l10n/` or `i18n/`. Use a two-letter language filename with an optional script or region, for example `locales/fr.json` or `i18n/zh-Hant-TW.json`. Both conventions require ordinary non-executable files. A new file must satisfy the content checks before review.

Run `at task run <TASK-ID>` to use Codex for implementation, repairs and phase reviews. The small-mode final gate requires the existing consented Claude peer. Each peer dispatch uses the driver’s `--timeout` and passes its `--budget-usd` hint to Claude (`0` omits the hint). The runner reports a pending final when that peer is unavailable. Project policy can require an available peer during startup or add native reviews that conflict with this assignment. Tasks requiring custom `--check` commands or an `agents.readinessCheck` shell script are ineligible. The driver still runs its built-in state and ledger checks. It validates declared content in the reviewed Git tree before accepting each phase or final repair. A matching `Maintenance scope` row also enables historical phase check receipts.

The driver records the path and content digest of each run output at its producing step. The receipt lives under `at-maintenance-outputs/` in this worktree's Git directory, keyed by task and starting commit. Resuming requires that receipt and its matching outputs, including ignored diff packages. An extra, missing, independently staged or edited output stops dispatch and commit.

The maintenance final binds the peer report and dispatch to the content Git packaged for review, including clean conversions. Resuming, explicit `at task run-state check <ID> --final`, and `at task archive-evidence <ID>` rebuild the declared files in a private index with Git’s configured conversions. Closeout checks the resulting coverage against the approved peer evidence before creating the archive bundle. Earlier approvals without packaged coverage require a new review. Passive `at task status` checks bounded plain content. It leaves the final unknown when Git attributes specify a conversion or automatic line-ending conversion is enabled.

For a single identifiable Claude final call, its dispatch receipt records the requested model and effort, the effective settings Claude reported, and its reported dollar cost when available. A format retry leaves these peer measurements unknown.

The binding applies to this driver's managed role dispatches for one serial task, including `--phase` and `--retry-blocked`. Dispatch receipts identify what the controller launched. Agent tool calls, Git hooks, other local commands, chat sessions and supervisor processes have separate execution paths. A worker report cannot establish provider-wide usage or approve the final gate. Execution authorization and peer consent are separate prerequisites.

Differences from the skill:

- `--mode` is the review tier. `auto` (default) picks `risky` on `--security`, a Design section or
  `Execution: orchestrated`, else `normal`; `large` is the old name of `risky`. Every phase uses an
  implementation worker. `small` and `normal` use one combined phase reviewer; `normal` adds the security
  reviewer when a changed path looks security-relevant. `risky` uses spec and quality perspectives. A phase
  diff over 40 paths gets a split-or-freeze note. Final uses an anchored reviewer
  (the enabled peer when available) and, in the `risky` tier, a separate unanchored reviewer. A tier never
  waives a perspective or provider the review policy requires. Every scripted run includes a final review of all task-wide acceptance criteria. Project policy can add
  security, simplicity, independent acceptance and provider requirements. Check effective policy
  and available evidence with `--dry-run`.
- `--check` supplies required executable checks. The execution worker runs them. `--security` adds
  an initial security review. Repairs use outstanding findings and the actual repair diff, reopening
  affected perspectives. A larger mode preserves the consumed repair budget.
- Only blocking findings reach a repair (`agents-core:subagent-protocol` §"Fix loop"). The rest are written to
  `phase-N/followups.md` and `final/followups.md`, and a phase accepted after repairs or with follow-ups gets
  `Decision: phase N accepted — blocking 4→1→0; follow-ups 2 in <run>/phase-N/followups.md` in `state.md`.
- `--harness oc-glm` is an opt-in implementer backend (GLM through a local `oc-glm` OpenCode wrapper).
  Implementers try it first; every review, and every other role, stays on the native harness (claude if on
  `PATH`, else codex). A failed GLM dispatch falls back to the native implementer with a
  `Decision: implementer falls back from oc-glm to <harness>: <reason>` line, and reruns of that dispatch go
  native. A rate or quota error starts a one-hour cooldown for the repository, during which every GLM dispatch
  falls back. A GLM reply never reviews a gate and never stamps. With the binary missing the run goes
  native. Its brief names targeted checks only: a GLM implementer never runs the full test suite.
- At the repair cap the worker preserves findings and edits. The objective ledger records consumed
  allowance across invocations and continuations (see “Scripted resume and objective budgets”). In an `Execution: unattended` task
  (a comma-separated cell: `orchestrated, unattended` counts, `not unattended` does not) pass
  `--at-review-cap continue` (default `park`; in a chain it applies to every task). The flag is the only
  source of this rule: the task file is writable by the implementers the driver dispatches, so the
  driver reads nothing about it from there. `continue` commits only
  when the loop really reached the cap and every open review is a `FAIL` whose header reads exactly
  `## Findings: N (C:x I:y M:z)` with x+y+z = N = the numbered findings parsed, no critical anywhere;
  any doubt parks, so a reply without a counted header (the security auditor's today) always parks. The
  `Decision:` line in `state.md` and the commit message name each open finding by severity, stage and
  review file, never by its text. A fix round whose implementer returns `BLOCKED`, `NEEDS_CONTEXT`
  or no status blocks the row and commits nothing.
- `After:` lines (`agents-tasks:task-ledger`, todo-convention) order the phases: a phase runs once
  every phase it names is committed (`reviewing` counts only under `--no-commit`), a phase without the line waits for the previous one. An `After:`
  naming a phase that does not exist, or a cycle, is an error before any phase runs (exit `2`). A row
  that ends `blocked`, including after a dispatch timeout or failure, no longer stops the run: its
  edits go to `git stash` (`at task run: <ID> phase N not finished`, named in the row's `Note:`; a
  failing `git stash` aborts the run), the phases that do not depend on it still run, and its
  dependants are set `parked` with a `Note:`. With `Execution: unattended` the failed row itself is
  `parked` too, since nobody answers a `blocked` one. A rerun skips `blocked` rows and rows parked for
  their own reason unless `--retry-blocked`; a row the driver parked only because of a dependency is
  re-evaluated and runs once that dependency is committed. A baseline-check failure, a commit failure
  and a failed post-phase check still abort the run (exit `1`), and so does an implementer that
  commits: the driver compares `HEAD` with the phase base after every implementer dispatch. `--phase N` ignores `After:`.
- What is committed is what was reviewed: when a review's diff is packaged the driver stages the phase's work and
  records its tree (`git write-tree`); just before the commit it takes the tree again, and a different one (a file
  written after the review, also by a check) blocks the row with `the tree changed after review (<paths>)` instead
  of committing. The commit adds only the driver's own paths on top: the run directory, the task file and the
  ledgers `at ledger sync` writes; a failed commit, the run-state one included, aborts the run (exit `1`). Every
  git process the driver starts runs with `GIT_NO_REPLACE_OBJECTS=1`, so a replace ref cannot show reviewers other
  content than the commit stores. SIGINT and SIGTERM terminate every running harness (each runs in its own
  process group), release the lock and exit `130` and `143`.
- Lanes: `--lanes N` (1-3, default 1; not with `--no-commit`) runs phases at the same time. A phase states its
  scope fence in `Files:` lines under its heading (comma-separated repo-relative paths, no glob, no `..`; several
  lines add up; no convention names one elsewhere). A wave is the ready phases whose fences do not overlap, lowest
  first, at most N; a phase without a valid `Files:` line never shares a wave, and a wave of one runs the ordinary
  serial loop. `--dry-run` prints the planned waves. Each lane is a worktree beside the repository
  (`<repo>-lane-<ID>-p<N>`) on branch `at-lane/<ID>-p<N>`, run by its own `Runner` through the same phase loop, one
  process tree per lane. A lane commits its reviewed tree only, never the task file or run directory, and only on
  its own branch (`HEAD` must be `refs/heads/at-lane/<ID>-p<N>`); its `state.md` is a private copy. An implementer
  commit in a lane blocks that lane like any implementer commit. Only the driver thread, under the run lock,
  writes `state.md`, the task file and the integration branch.
- A wave is one transaction on the integration branch. The driver commits the run state, then saves `Note: wave K:
  base <sha>, phases a, b` before the first merge. Lanes merge lowest phase first by the full SHA the lane's
  `Runner` committed (`git merge --no-ff`; that commit's tree must be the one its last review saw and its only
  parent the base, so a commit put in its place can differ in its message only), then every `--check` runs. A refused merge (`merge refused: <git's last line>`), a conflict (`git merge
  --abort`, never resolved) or a red check puts the integration branch back to the SHA before that merge (files a
  check created are removed with it) and parks
  the lane (`blocked` when the task is not `unattended`), worktree kept; the rest go on. One `Stage: both` review of
  `base..HEAD` (`wave-<K>/review.md`) follows; its prompt names each phase's fence and the paths a lane changed
  outside it. A failing review, or anything dirty in the integration checkout outside the driver's own files (an
  implementer that wrote outside its lane; those paths are named, edits to tracked files are saved to
  `wave-<K>/stray.patch`, untracked ones are left in place), undoes the whole wave: the
  branch goes back to the base, every merged lane is parked or blocked with its worktree and branch kept, and
  `Note: wave K: undone — <why>` says so. On a pass the driver ticks the task file, syncs the ledgers, sets the rows
  `committed`, notes `Note: wave K: done` and makes one bookkeeping commit (`chore: <ID> wave K`) of its own paths,
  then removes the merged lanes. If that commit fails (a pre-commit hook), `state.md` returns to its text before
  the done lines, nothing stays staged, the run exits `1` and the wave stays open for the recovery below. A wave
  that merged nothing uses no wave number. Recovery after that exit `1` (the pre-commit gate rejected the wave
  commit), in this order. (1) Rerun `at task run`: it dispatches nothing and prints `git reset --hard <wave base>`;
  run that. It drops the lane merges and the wave's notes; every lane keeps its reviewed commit on its branch.
  (2) Only now fix what the gate rejected (a fix made before the reset is lost): in the lane's branch when it is
  lane code, otherwise as its own commit. (3) Rerun: each kept lane is reported and its row parked. Per lane,
  either merge it by hand (`git merge --no-ff at-lane/<ID>-p<N>`, then the checks), set its row `committed` with
  the merge SHA in `state.md`, tick the phase in the task file and commit both, after which the next run removes
  the lane; or remove its worktree and branch and set the row back to `pending` to build the phase again
  (`--retry-blocked` does the same for every blocked or parked row of the task). "Back to a SHA" means `git reset`
  to a SHA the driver recorded, with the files outside the run directory restored; the run directory is the
  driver's record and is saved from memory.
- Recovery after a kill, at the start of every run (with or without `--lanes`, also `--phase N`): a `Note: wave K:
  base <sha>` without its `done` or `undone` line stops the run with exit `1` before any dispatch and prints the
  recovery: `git reset --hard <sha>` (the base holds the run state as it was before the wave), then rerun; the
  driver resets nothing itself. Then every lane worktree and `at-lane/<ID>-p*` branch of the task is looked at: one
  that is clean and holds no commit of its own (its tip is on the integration branch's first-parent line) is
  removed and its phase runs as usual, and so is a clean one whose row is `committed` and whose tip is an ancestor
  of `HEAD` (a run killed before it removed its merged lanes); one that holds work (uncommitted changes, an unmerged commit, or a merged
  lane commit) is reported, its row is parked with a `Note:`, nothing is deleted, and that phase is not run,
  serially or in a lane, so a phase is never implemented twice. Merge or remove it by hand and set the row to
  `pending`. Harnesses of a run killed with SIGKILL may still write in their worktree; a rerun only removes clean,
  empty ones.
- Chain: `at task run <ID> <ID>...` first checks every id (`[A-Z][A-Z0-9]*-<n>` with a task file; else
  exit `2`, nothing runs), then runs the tasks in the order given and skips one whose `Blocked by` task
  is not `done`. A task this chain ran counts as done only when all its rows are committed (not after
  `--phase N` or `--no-commit`).
- Exit codes: `0` every row of every task committed and the final review passed, except that
  `--phase N` and `--no-commit` also exit `0` with rows not committed; `1` a row is `blocked` (a dispatch failure or timeout is `4` in an unattended run, where the row
  is parked, and `1` otherwise), the lock is held, the state is invalid, a post-phase check or the
  final review failed; `2` bad arguments, an invalid task id or `After:` graph, or no harness on
  `PATH`; `4` the run finished with `parked` rows or a skipped chain task and no `blocked` one. `1`
  wins over `4`.
- `--model` / `--effort` apply to implementers; `--strong-model` / `--strong-effort` to reviewers,
  final reviews and the fix round after two failed ones (each defaults to its routine value; the
  routine values default to `at models resolve implementer --provider <harness>`, the strong ones to
  `at models resolve escalation --provider <harness>`, never the owner's default). Effort is passed as the harness names it. The execution-log
  headings record what was set: `(at task run, claude, model sonnet/opus, effort medium/high)`.
- `driver.log` in the run directory records each dispatch’s CLI settings, exit status, recognized failure category and provider-reported cost. Prompts and raw subprocess stderr stay outside portable logs.
- Every dispatch is bounded: `--timeout` kills a silent process and marks the row `blocked`;
  `--budget-usd` is passed to `claude -p` as `--max-budget-usd` (Codex has no equivalent — the
  timeout is the only cap there). A reply without a status block is asked for once more, like the
  `SubagentStop` hook does for subagents, then the row is `blocked`.
- One run at a time: the `lock` file refuses a second driver while the first is alive.
- After each commit it runs `at task run-state check` and `at ledger check`; a failure blocks the next phase.

## Morning report

`at task report <TASK-ID>... [--since <rev>]` writes `docs/tasks_manager/_reports/<date>-<TASK-ID>.md`
(`<date>` = commit date of `base_rev`), a function of the run's ledger: the commits recorded in the
phase rows, in row order, not of HEAD, so a rerun is byte-identical. Commit it with the run. "Needs
you" is what is open now: `parked` and `blocked` rows with their ledger lines, and `Note: parked`
lines (`Note: parked: <question>` and the driver's `Note: parked phase N: ...`) while a row is not
`committed`; afterwards they sit under "Parked during the run". `--since <rev>` adds the commits
`rev..HEAD`. A task with no run state is read from its archived `## Completion summary` (dated by its
`Base:` line or `--since`); one with neither is an error. "Needs you" also lists every row of an
unarchived task that is not `committed`, the driver's `Note: blocked phase N: ...` lines and its last
`Note: run aborted: <reason>` line. `at ledger check` accepts `_reports/`, and `at task run` neither
refuses a tree for an uncommitted report nor stages or stashes one.

## Scripted resume and objective budgets

The execution worker owns the run-directory lock before loading or creating state. A lock on a
live process is busy. For a foreign host, confirm the worker stopped before using `--force-unlock`.
A receipt under `phase-N/dispatches/` or `final/dispatches/` reserves the call before launch.
Its ID, role, requested settings, elapsed seconds, result and session bind the returned evidence
to that worker. A reserved call left by an interrupted process needs reconciliation against the
saved edits and its receipt. A completed call with matching inputs can be replayed from the receipt.

`phase-N/gate.json` holds the review tree, phase findings, charged repair waves and a saved stash
when a blocked phase was set aside. Each repair has its own `findings-R.md`, `fix-R.patch` and
`disposition-R.json`. Unchanged final acceptance reuses `final-outcome.json` after checking the
current contents, criteria, command list, perspectives and checksums of the referenced reports.
Local provider consent is evaluated in the code checkout. A changed input reopens coverage.
Spec-blind acceptance requires a separately isolated validator and an owner-supplied public interface.

For a scripted translation or documentation task bound to maintenance providers, an owner-recorded
`decide` or `full` grant includes a second final repair when no committed policy specifies the cap.
An explicit final `fix_cap` wins. The second repair requires changed, independently reviewed contents
and new findings. Both repairs share the objective ledger. A repeated finding, unchanged contents or
a zero per-call budget holds the follow-up. At a recorded maintenance hold, continue other ready work.
If all work waits, a supervised worker asks its supervisor the exact printed `maintenance final hold`
question and supplies the failing criterion and recommended disposition in the options and recommendation.
An interactive coordinator gives the owner the same decision directly. A new paid pilot requires its own authority.

For native supervised maintenance in a dedicated translation or documentation checkout, the owner
can authorize two final repairs in advance. Before the run pins its base, commit the following
setting in `.agents/review-policy.json`. Merge it with any existing rules and preserve stricter
requirements. This gate setting applies across the checkout. Use a task-specific, finite owner
extension for an already pinned run or a mixed-purpose repository.

```json
{"version":1,"gates":{"final":{"fix_cap":2}}}
```

Each review round records its blocking-finding count in the objective record (`blocking_history` of the gate,
beside its `ceiling`), so the trail survives resume: `4→1→0` reads "4 after the first review, then 1, then 0".
The repair ceiling is how far a gate may be extended without the owner: 5 repairs for a phase and 3 for the
final review, or the smallest `repair_ceiling` a committed review policy sets for the gate.

At the cap the driver prints the next step. While the last round left strictly fewer blocking findings and
the allowance is under the ceiling, the row is parked as `decide` and a supervisor at level `decide` or `full`
extends it; the command refuses a supervisor at level `strict`, a count that is not shrinking and a total past
the ceiling, and prints the `Decision:` line it records:

```bash
at task objective extend AUTH-007 --gate phase-2 --extra 1 --authorized-by supervisor:<profile> --reason 'blocking 4→1'
# Decision: phase-2 extended by 1 repair(s) by supervisor:<profile> — blocking 4→1; ceiling 5
```

A coordinator without a supervisor applies the same two conditions itself, names itself in `--authorized-by`
and writes the `Decision:` line in `state.md`. Otherwise the row is parked as `owner-only`: an exhausted retry
reproduces its blocker, and only an owner-authorized, finite extension naming the gate, owner and reason funds
another repair. Then run `at task run ID --retry-blocked`. For example:

```bash
at task objective extend AUTH-007 --gate phase-2 --extra 1 --authorized-by owner --reason 'Changed parser design approved'
at task objective link AUTH-008 AUTH-007 --reason 'Continue the same blocked consumer objective'
at task objective status AUTH-008
```

`docs/tasks_manager/_objectives/` survives closeout. An explicit link transfers the predecessor's
allowances and rulings to its successor. Preserve this history when committing run bookkeeping.
For iterative plan reviews, reserve one call before dispatch with
`at task objective critique AUTH-008 --scope migration --plan path/to/plan.md`. Record the returned
decision with `at task objective verdict AUTH-008 --scope migration --verdict REVISE --ruling '…'`.
One changed revision may receive a second critique in that scope. A repeated revision or consumed
allowance requires a disposition. Use a distinct scope for genuinely independent criteria.

For an interrupted dispatch with a recoverable reply, the delegated execution worker inspects the
worktree and runs `at task objective reconcile ID --receipt DISPATCH_ID --report recovered.md
--authorized-by OWNER --reason 'Verified returned work against the saved checkpoint'`. Reconciliation
attaches the result to the original reservation. Resume through the worker and keep the charged wave.
