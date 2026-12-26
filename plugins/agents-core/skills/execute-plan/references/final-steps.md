# Steps 6 to 8: final validation, final review, closeout

## 6. Final validation

Run step 5.12 first ([phase-loop.md](phase-loop.md) §"5.12 Re-validate the remaining plan"). Run `at task size <TASK-ID> --final --patch` → `_runs/<TASK-ID>/size.md` and
`final/diff.patch`, log its `Total:` and `Flagged:` lines (`at task log <TASK-ID> TEXT`), and at code net ≥ 600 or
≥ 15 files add `Note: PR size <…>; split candidate: <yes|no, why>` to `state.md`.

Then start the whole final round in **one message**; no part of it waits for another:

- an `execution-worker` that starts each of these as its own background job (`at job run --name <name> --
  <command>`) and returns the job names: the final required checks (e2e only here unless a phase required it
  earlier; record why when e2e is `N/A`, and do not invent a harness the plan did not ask for), the peer review
  of step 7, and the focus seats of [review-gates.md](review-gates.md) §"Fan-out round";
- `spec-validator` over **all** acceptance criteria (`_runs/<TASK-ID>/validation.md`) wherever public behavior can
  be run: it is blind to the implementation and runs fault-injection probes, also on behavior the change relies
  on but did not touch, which is where a read-only review cannot look. Record `n/a: <why>` when nothing can be
  run. A required blind gate needs a fresh validator with verified isolation;
- the unanchored `reviewer` of step 7.

Jobs that share a one-at-a-time resource take it with `at lease run` (step 5.9). Wait once per lane
([context-budget.md](context-budget.md) §"Waiting and status reads"): `at job wait <name>`
for a job, one blocking wait for a subagent, never `sleep N; cat`. Failed checks and findings go to the final
repair below.

## 7. Final whole-task review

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
[review-gates.md](review-gates.md) §"Fan-out round": 2-3 focus seats beside them, one
frozen findings list from every lane, one final repair, one peer re-run. A docs-only or single-area diff skips
the seats; the rest of this step is unchanged.

A separate simplicity pass (`Stage: simplicity` → `final-review-simplicity.md`) or an architecture pass runs only
when the task or plan asks for it. **Every rung that ends with code commits** (small mode too) gets the peer, run
with cwd = the checkout that holds the code diff; exit 3 on a `required` checkout parks that push
([review-gates.md](review-gates.md) §"Final peer"). Before closeout run
`at task run-state check <TASK-ID> --final`.

- All `PASS` with no blocking finding: `at task tick <TASK-ID> --acceptance`, record the result, proceed to
  closeout. Non-blocking findings go to `final/followups.md`; closeout files them.
- A failed check, `(diff)` critical finding or unmet criterion starts the bounded final repair in
  [review-gates.md](review-gates.md) §"Final repair": the repair stays uncommitted through
  independent re-review and is committed only after checks and review pass for the current inputs.

## 8. Close out the task

After the final review passes, delegate verified tracked-task closeout to the execution worker using
`agents-tasks:complete-task`, without waiting for a separate closure request. Close only when the whole task
scope is complete, including other repositories; continue an authorized task chain after closeout succeeds, else
report the blocker and keep dependent tasks waiting. Wait in-turn for the closeout worker's terminal result even
after its last write (a committed row can make the Stop hook report `DONE` early), then answer the owner from it. The armed gate denies `Write` and `Edit` outside the memory directory.
On failure, reconcile the writes before retrying.

**Other sessions.** Before the run's result merges to the default branch, run `at sessions` again in that repo and
settle an overlap as at the start (`agents-core:subagent-protocol` references/other-sessions.md); then send the commit
id to a session that overlapped.

**Every repo, one report.** "Finalize it" and "open the PRs" cover each repo the change reaches, the UI included
([repo-scope.md](repo-scope.md) item 3). Report the work as ready only when every one of those PRs is open, and
list them together in merge order. If the owner needs one early, name the PRs still missing in the same message.

**Ready for review.** Before the run says a PR is ready, a worker runs `at pr ready --task <ID>` from the
checkout that holds the run state, with `--repo <code checkout>` in a split run (`agents-core:git-discipline`;
`--dry-run` shows the steps). With no `ship` list or no run state, it does the ship checklist by hand, then
`git push -u origin <branch>` and `gh pr create`. For a UI change, first serve the
`preview:` line of `AGENTS.md` Commands when it is filled: a worker runs
`at lease take <resource> --for <TASK-ID> --serve` when the resource declares `serve`; else it takes the lease
without `--serve` (`--ttl <minutes>` for an entry with no `kind`) and runs the `preview:` command itself. It
checks a declared `health` with `at lease resources --health` and reports the URL, without asking
([context-budget.md](context-budget.md) §"Waiting and status reads").

**Stacked work** learns of a merge with `at pr status --task <ID> --wait <seconds, at most 3600>`: exit 0 all
merged; 3 at the timeout (`pending` lines), and at once for a PR closed unmerged, a `gh` failure or no recorded
PR. Wait only when open work needs the merge; a pending merge never holds a closed-out run.

Merges at closeout: open the hub PR when the hub branch is not the default one, record it as `PR: <url>` and run
`at pr merge` on it in the same step (it waits up to 10 min for pending checks); on a refusal fix it and retry
once, then park it with a `Note:`. Never ask about a hub PR. List the code PRs still `Merge pending:`
(`at pr status`) in the closeout report and the final notification ("N merges wait for you: <urls>"); write
`Awaiting merge: <url> …` in the task's Execution log and keep the task in `_todos/` as `in_progress`, so the run
guard ends the run.

A standalone plan closes with the plan receipt ([run-state.md](run-state.md) §"Without
agents-tasks"). Verify the final diff and commit scope before declaring closeout; report unresolved changes if
the grant precludes a required commit. Never squash early or remove run evidence before closeout consumes it;
`agents-core:squash-workspace-commits` is optional afterwards.

Before a release, commit every report written after the last commit (the release report, `final/release.md`) and
every file under `RUN/replies/`, as `docs: record the <X.Y.Z> release`, so the clean-tree check in `release.sh` passes.
No script writes these files.
