# The phase loop in detail (step 5)

SKILL.md step 5 lists every sub-step with its command and done test; this file holds the rules of 2, 4 to 10 and
12.

## 5.2 Brief

`at task phase start <TASK-ID> N [--fence PATH]... [--note TEXT]...` runs the dirty-tree and
baseline checks (a failing required baseline stops the phase and its output stays in `state.md`; only the
owner's quoted `Ruling:` accepts it as a baseline) and writes `phase-N/brief.md` plus `prompt-implementer.md`. Pass the **scope fence** with
`--fence` and any step-1 clarification, or the lines of briefs.md §"Notes for the implementer", with
`--note`; `Interface:` and `Ruling:` lines come from `state.md`. Implement only that phase; if the brief would
need a later phase's work, update the plan first.

## 5.4 Implement

Dispatch one scoped `implementer` (resume per `agents-core:dispatch-first`) with a one-line prompt naming `prompt-implementer.md`. On
`NEEDS_CONTEXT` answer in a new `--note` and send it to the phase's implementer thread when one is live, else re-dispatch; on `BLOCKED` triage per
`agents-core:subagent-protocol`; never re-dispatch an identical prompt. With `implementer:` in `state.md` the
peer implements instead (`at peer run --role implementer --state <state.md> --phase N` → `phase-N/report.md`,
fix rounds append a `## Fix round R` section) and you do not edit code yourself. Never start `codex exec` or `claude -p` by
hand for any role.

## 5.5 Package and start the gate

`at task phase package <TASK-ID> N` stages the tree, writes `diff.patch` (git-ignored,
regenerable), `size.md` (`Flagged:` marks growth that needs a reason) and one prompt file per review the
policy requires, and sets the row to `reviewing`. An implementer that changed nothing is reviewed against the
run's diff since `base_rev`. By hand: `git diff <BASE> -- <scope fence>` into `diff.patch`, then
`at task size <TASK-ID> --phase N --patch`.
**Start the gate in one message.** When the implementer returns, freeze the tip, then start in **one message**
every reviewer the gate requires (step 6) and the peer where the policy requires it. No commit until every
required reply is in. The same fan-out as step 6's final round
([review-gates.md](review-gates.md) §"Fan-out round"), without its seats. The scoped
checks are not part of it: `at task phase commit` runs them once, on the reviewed tree. A reviewer that does
not reply is dispatched once more, with the same `Report:` path (it is still free); if it still does not reply, that gate is parked (the row is `blocked` for
that gate), the other lanes go on, and no repair opens on partial reports: `at task phase verdicts` needs
every report. No packaging or execution worker reruns tests the implementer just ran.

## 5.6 Review

Read-only. A reviewer's reply *is* the report: dispatch with a one-line prompt naming its
`prompt-reviewer*.md` file and a `Report: <path>` line with the path `package` printed under "reports go to"; the
stop hook saves the reply
(contract: `agents-core:subagent-protocol`). Dispatch every report-producing agent in the background where the
harness allows. Check the file exists and keep only the verdict block in mind; open it only to adjudicate a
finding. A missing file: [runtime-claude.md](runtime-claude.md) §"Failure handling". A
peer run's report is its `--out` file; point at it, never copy it. The hook never overwrites a file: use a distinct
receipt and report path for an authorized changed dispatch. The spec judgement is the **phase checklist**; task-wide criteria are
verified once in steps 6–7, so a reviewer that fails a phase for a later phase's criterion is answered with
that, not with a fix round. Size the review to the phase
([review-gates.md](review-gates.md) §"Size the phase review").

Then `at task phase verdicts <TASK-ID> N` reads the reports, fills the row (`Spec`, `Quality`, `Security`,
open count) and records each `Verdict`. While a verdict is `FAIL` or a blocking finding is open (`(diff)`
origin only, `agents-core:subagent-protocol` §"Fix loop") it reserves the repair against its gate, writes
`findings-R.md` and the fix prompt, and sets the row `fixing`. Other findings go to `phase-N/followups.md`.

## 5.7 Fix loop

Effective gate cap, default two rounds. The execution worker snapshots the pre-fix worktree
and merges the findings of every reviewer and the peer by **site** (file and line), never by class; each
distinct failing input stays in the list. **One fix round fixes them all.** Hand `findings-R.md` to the scoped
implementer with the fix prompt; then `at task phase package <TASK-ID> N --fix R` writes `size-fix-R.md` and
the re-review prompt. Add `Note: Phase N fix R: code net +N (<files>)`. One re-review, Claude and the peer in parallel,
reads only `findings-R.md`, the fix diff and that size file (`re-review-R.md`; a security finding goes to the
`security-auditor` → `re-review-R-security.md`). Reopen another perspective when the repair changes its
boundary. Admit only newly demonstrated critical regressions or unmet criteria; record each disposition; then
run `verdicts` again. **Structural-round rule** (when a third round runs): when rounds 1 and 2 each grew the same code file, round 3
uses the structural prompt (briefs.md §"Fix prompts") on the strongest model; if it still grows the file, row
→ `blocked` with a note naming the shape problem, ask nothing, and go on with independent work.

## 5.8 Adjudicate at the cap

Rounds past the cap (two by default) exist only under `at task run`, at level `decide` or `full`, while the
blocking count reached a new minimum within the last two, up to the repair ceiling; a run you coordinate
yourself adjudicates at the cap (ceiling default: cap plus two;
[scripted-driver.md](scripted-driver.md) §"Scripted resume and objective budgets").
The follow-ups go to `phase-N/followups.md` (closeout turns them into tasks); the execution worker writes each
`Ruling:` line. The owner's ruling on data or evidence loss: `agents-core:subagent-protocol` §"Fix loop".
Escalating mode retains the consumed allowance.

## 5.9 Verify and record

After a repair, run the failing case first. The execution worker then runs the
phase's scoped checks (its `Checks:` line) through `at task phase commit`, which records the output in
`checks.log`; they run once, on the reviewed tree. A phase commits on scoped checks: the full
suite runs once per task, in step 6's final round, unless the phase carries a `Suite: required` line, which
adds it before that commit. When the peer asks for a check, the execution worker runs it. The implementer returns any command over two minutes to
the execution worker. Before a batch of jobs over ~5 minutes each, list each job and the resource it holds, run
those that share none concurrently up to each resource's limit, write `Schedule: <steps, wall time each, total>` to `state.md`, tell the
owner the total, and re-estimate when a step runs 30% over. Jobs, waits and leases:
[context-budget.md](context-budget.md) §"Waiting and status reads". Record any interface
later phases depend on: `at task run-state set <TASK-ID> --phase N --line 'Interface: …'`.

## 5.10 Commit

`at task phase commit <TASK-ID> N --type T --summary TEXT [--why TEXT]` (the worker adds
`--check CMD`) runs the checks to `checks.log`, ticks the phase, appends the execution-log entry (what
changed, verdicts, rulings, the `Total:`/`Flagged:` lines of `size.md`), syncs the ledger, stages the scoped
files, task or plan and run directory with explicit pathspecs, commits in the format of
`agents-core:git-discipline` and sets the row `committed` with its SHA. It refuses when the tree changed since
the last review. Failing commit hooks are fixed and the checks rerun; never commit a phase with failing
required tests, unmet criteria, an unruled open finding, or a task file that does not reflect it.

## 5.12 Re-validate the remaining plan

After a row closes, after a scope change, and before any `Cost: high`
step: drop each remaining step that existing evidence covers or whose `Needed-if:` is false, with a
`Decision: drop` line, as in [revalidate.md](revalidate.md).
**A scope change re-baselines the code, in the same turn as the plan.** When the owner narrows or replaces
the design, dispatch a worker to list every file the branch adds or changes against the new scope
(`git diff --stat <base_rev>`): `keep` or `drop` per file, logged as `Decision:` lines. Dropped code leaves
the branch before any further phase starts: copy the tip to a local `park/<TASK-ID>` branch, then delete the
dropped files, their tests and their fixtures in one commit. `at check --skip-commands` in the code checkout
shows what nothing uses any more. Rewriting only the plan leaves the old design's code on the branch, where
every later review reads it as intended.
