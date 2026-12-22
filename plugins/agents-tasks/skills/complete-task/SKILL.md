---
name: complete-task
description: "Complete or cancel an active task: reconcile progress, fill completion harvest/summary, optionally squash task commits, archive it, and sync ledgers. Use when an authorized task finishes implementation and verification, before advancing an authorized task chain, or when the user asks to complete, close, cancel, or archive a task."
metadata:
  source: playbooks/skills/productivity/complete-task.md
  pack: task-management
---

# Complete Task

## Purpose

Close out a committed task safely. This workflow turns an active task into an archived `done` or
`cancelled` task only after acceptance checks, progress reconciliation, final execution notes,
completion harvest, generated ledgers, and strict validation all agree.

Use this workflow when work was completed but the task was never moved to `done`. Do not leave
implemented work sitting in `_todos/` just because the closeout step was missed; verify it, update the
task file, harvest the outcome, and archive it.

Completing an authorized task includes its local closeout. Invoke this workflow without waiting for
a separate user request once implementation and verification are complete. In an authorized chain,
close and commit the current task before starting the next one. This does not authorize selecting
unrequested tasks, cancelling work, publishing, or bypassing an explicit human acceptance gate.
The orchestrator owns closeout; implementation subagents report their results to it.

Follow the `agents-tasks:task-ledger` skill (references/todo-convention.md) for the task format and lifecycle.

## Prerequisites

The project must have `docs/tasks_manager/` initialized. If it is missing, run `at init --with-tasks` first.

## Process

### 1. Select the task

Accept either a task ID (`AUTH-001`, `T-004`) or a path under `docs/tasks_manager/_todos/`. Read the
task file. If it is already in `_todos_archived/`, report that it is already closed and stop.

### 2. Decide the terminal status

Use `done` when the acceptance criteria were met. Use `cancelled` when the task is intentionally not
being completed. Do not infer cancellation silently; the user or task history must make that decision
clear.

### 3. Verify acceptance, progress, and tests

For `done`:

- Check every acceptance criterion and phase item that must be complete. For a task with more than
  one phase or an execute-plan run, run `agents-tasks:verify-task` first and act on its verdict.
- Resolve `Spec refs` and task-local spec/design sections. If the task implemented, partially
  implemented, superseded, or invalidated a durable spec, update that spec's status/evidence or record
  a follow-up when the update is outside closeout scope. A design leaf named in `Spec refs` is
  brought up to date before closeout, per `agents-tasks:design-doc` §"Refresh a leaf"; if the task
  changed behaviour and no leaf changed, say why in `Resource updates`.
- Reconcile the task's phase/progress checkboxes with the actual completed work. Mark only items with
  evidence from code, docs, tests, commits, or execution logs.
- Reuse a passing final review and push-gate stamp that cover the current tree; dispatch no new
  reviewers for it. Only a changed tree or an uncovered range gets a fresh review.
- Run the related tests listed in the task, unless the task says `N/A - <reason>`.
- If a listed test cannot be run, record the exact command attempted and the reason.
- Keep the task active if any required criterion or check is failing or unverifiable, a required
  review is unresolved, or explicit human sign-off is outstanding. A verification verdict of `GAPS`
  or `HUMAN_NEEDED` blocks `done`; report the specific blocker instead of requesting routine closure
  approval. Check the entire task scope, including all participating repositories, before closing.
- If the work appears complete in the repo but progress markers were stale, record that this is a
  closeout reconciliation in the execution log instead of pretending the progress was updated earlier.

For `cancelled`, record the reason and any useful partial validation instead of claiming acceptance.

### 4. Append the final execution log

Add a timestamped entry under `## Execution log` with:

- actions taken
- decisions made
- test or validation results
- final outcome

Keep the log append-only.

### 5. Fill the completion harvest

Add `## Completion harvest` (after the execution log) with every row filled:

```markdown
| Item | Result |
|------|--------|
| Resource updates | docs/resources/... or None |
| Area updates | docs/areas/... or None |
| Follow-ups | I-NNN... or None |
| Notable decisions/deviations | short note or None, including spec status changes or skipped spec reconciliation |
| Dropped steps | <step> — <evidence> (one per `[~] Dropped:` item), or None |
```

Use explicit `None` rows when there is nothing to harvest. If a follow-up is needed, capture it with
`agents-tasks:capture-idea` first and list the `I-NNN`. A run's non-blocking review findings wait in
`_runs/<TASK-ID>/phase-N/followups.md` and `final/followups.md` (`at task report <TASK-ID>` counts them):
file each one that still holds as a task (`agents-tasks:add-task`) or an inbox idea, drop one that no
longer holds with a one-line reason in the execution log, and list the ids in `Follow-ups`. A dropped step listed there needs its
`Decision: drop` line and a `dropped-covered` result from `agents-tasks:verify-task`; one without
either is not dropped, and the task stays open until it runs.

### 6. Write the completion summary

Add `## Completion summary` with a short outcome summary and final validation state. Include any tests that were skipped or could not be run.
For each required check (a phase check, a `Related tests` entry, a full-suite run the task asks for) that did not run,
add one line `Check not run: <name>: <reason>`, where `<name>` is one word (`full-suite`). Write these lines only for checks that did not
run; when every check ran, write none (not `Check not run: none`). `at sup land` refuses
such a task unless the owner allowed it with a `Defaults:` line `Check not run: <name>` (or `any`) in the Unattended run
section of the task or its parent. When `docs/tasks_manager/_runs/<TASK-ID>/`
exists (the task ran through `agents-core:execute-plan`), copy its `Ruling:`, `Decision:` and `Note: parked` lines (both
`Note: parked: <question>` and the driver's `Note: parked phase N: ...`) from `state.md` into the summary, verbatim, one per
line, and add a `Base: <base_rev>` line (the `base_rev` of its front matter), so none of them is lost with the run directory
(`at task report` reads them back from there and dates the report by `Base:`).

When live run state exists, the delegated execution worker runs `at task run-state check <ID> --final`,
then `at task archive-evidence <ID>` before removing the run. For multiple code repos, name each slug in the task’s `Repos` row, map it in `.local/repos.map`, and record `Note: Code base <slug> <starting-commit>` in the run ledger before work. Each independent review records its own checkout and pinned revisions. The latter preserves repo-qualified
phase and task-attributed fix commits, current passing review references and a compact evidence bundle
under `docs/tasks_manager/_reports/`. Include that bundle in the closeout commit. Keep the live run
when either check reports a missing requirement.

### 6a. Delivery and merges

A task whose work is on a branch is delivered when that branch is pushed and its pull request is open. For each
checkout that holds the task's commits: `git status -sb` shows no `ahead`, and `gh pr view` shows a pull request
that is open or merged. Otherwise have a worker run `at pr ready --task <ID>` before step 7, from the checkout
that holds the run state (`--repo <code checkout>` in a split run): it runs the `ship` list, pushes (the owner's
git rules decide) and opens the pull request. With no `ship` list or no run state, the worker does the ship
checklist by hand, then `git push -u origin <branch>` and `gh pr create`. Never report a PR as ready for
review before the ship checklist passes. For a UI change, serve the repo's declared `preview:` first, under `at lease`.
A branch that exists only in one checkout is lost with it, and "landed" on a local branch is not delivered.

When `docs/tasks_manager/_runs/<TASK-ID>/state.md` exists: open the hub PR if the hub branch is not the
default one, record it in `state.md` as `PR: <url>`, and run `at pr merge <PR-URL> --task <TASK-ID>` on it
in the same step (it waits up to 10 min for pending checks). A hub PR is never a
question: on a refusal (a conflict, a failed check) fix it and retry once, then park it with a `Note:`.
Then run `at pr status --task <TASK-ID>`. While it exits 3 (a code PR still `Merge pending:`), do not
archive: keep the task in `_todos/` with `Status: in_progress`, add an execution-log line `Awaiting
merge: <urls>`, list the URLs in the report, and come back here once `at pr status` exits 0. A closed-out
run does not wait for that merge. Open work stacked on the PR learns of it with
`at pr status --task <TASK-ID> --wait <seconds>`; exit 3 with a closed-unmerged or `gh` line is a failure to
report, not a pending merge.

### 7. Archive

Update metadata:

- `Status` to `done` or `cancelled`
- `Updated` to the current ISO 8601 datetime
- `Last executed` to the current ISO 8601 datetime if work or validation was performed

Move the file to `docs/tasks_manager/_todos_archived/` without changing its basename. Remove the run
directory when one exists: `git rm -r docs/tasks_manager/_runs/<TASK-ID>` (`at ledger check` warns while
a run directory outlives an archived task).

### 8. Sync and validate

Run:

```bash
at ledger sync
at ledger check
```

If `--check` reports completion-harvest, status-directory, roadmap, or stale-ledger errors, fix them
before reporting success.

Commit the task's closeout and generated ledger changes with explicit pathspecs under the repo's
commit rules. If committing is prohibited or fails, report closeout as uncommitted and do not advance
the task chain as though it finished. When the task is delivered on a branch, have the worker rerun
`at pr ready --task <TASK-ID>` (or the manual push) after the closeout commit so the pull request holds it. In a
split run that pushes only code: push the hub closeout commit separately. Continue to the next already-authorized task after validation
and the closeout commit succeed; no separate "close this task" prompt is needed.

### 9. Optional downstream commit squash

For downstream repos, after the task is verified as `done`, archived, synced, and strictly validated,
you may squash the task's own execution and closeout commits into one final task commit. This is a
history-cleanup step, not a substitute for phase commits during execution.

Route the cleanup through the `agents-core:squash-workspace-commits` skill. That skill owns
the audit helper, safe auto-squash policy, pushed/shared-history refusal, unrelated-commit preservation
rules, backup-ref requirements, and final squashed commit-message requirements.

If the audit is blocked or uncertain, keep the phase commits and report that squash was skipped.

## Report

Return:

- task ID, terminal status, and archived file path
- acceptance/test result summary
- harvest rows that changed
- whether strict validation passed
- squash result, if attempted or skipped

## Quality bar

- Terminal tasks never remain in `_todos/`.
- Open or in-progress tasks never move to `_todos_archived/`.
- Archived tasks have explicit completion harvest rows and a non-empty completion summary.
- Linked durable specs are reconciled, or an explicit follow-up records why they were not updated.
- Generated ledgers and area blocks are synced and pass `at ledger check`.
