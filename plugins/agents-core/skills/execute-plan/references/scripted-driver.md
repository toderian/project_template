# Scripted driver: `at task run`

The driver runs the phase loop of `agents-core:execute-plan` without an orchestrating session. A worker launches it;
it writes the state files described in [run-state.md](run-state.md). To run one phase step by step, use
`at task phase start|package|verdicts|commit` (SKILL.md step 5). If an adapter or provider needs a run-wide grant
the owner has not given, report that and ask before widening the grant or substituting a provider.

## Flags and rules

`at task run <TASK-ID>... [--harness claude|codex|oc-glm] [--mode small|normal|risky|auto] [--phase N] [--check CMD]... [--security]
[--model M] [--strong-model M] [--effort E] [--strong-effort E] [--max-rounds 3] [--timeout 1800] [--budget-usd 5] [--no-commit]
[--no-final-review] [--lanes N] [--retry-blocked] [--at-review-cap park|continue] [--force-unlock] [--dry-run]` executes this loop without an orchestrating session: it writes the same files, one
process per dispatch, and commits each phase (`feat: <ID> phase N — <title>`; `at task phase commit --type` takes any lowercase type), leaving `state.md`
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
The repair ceiling is how far a gate may be extended without the owner. By default it equals the gate's cap
(two repairs for a phase, one for the final review), so nothing is extended; a committed review policy opts in
with a `repair_ceiling` above the cap, and the smallest one set for the gate applies.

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
