## Test plan

| Phase 3 check | Lowest layer that proves it | Test name(s) in test-hooks.sh |
|---|---|---|
| strict run, `BLOCKED owner: give the rulings` is sent back | Stop hook, fixture marker plus task file | `typed: strict run, BLOCKED owner: <text> is sent back with the grant hint`, `typed: a grant record alone makes the run strict`, `typed: a plan's state.md target reads Owner only: from its task_file` |
| any run, `BLOCKED merge: <url>` with open rows is sent back with the `at pr stack` hint | Stop hook | `typed: any run sends back a merge with the at pr stack hint: …` (3 message forms), `typed: a merge send-back is counted like any send-back`, `typed: a supervised merge stop is sent back too` |
| every row committed, `Merge pending:` lines present: run done, notice lists the PRs | Stop hook plus fake notify command | `typed: only Merge pending: left, the run is DONE`, `typed: the DONE notice counts the waiting merges`, `typed: the DONE notice lists the pending PRs, not the merged one` |
| strict run, `BLOCKED owner-only: release` with `Owner only: release`: let through | Stop hook, real `at grant check` | `typed: strict run, BLOCKED owner-only: release with Owner only: release is let through`, `typed: strict run, a data-loss: reason naming the path is let through` |
| strict run, `BLOCKED owner-only: anything that loses data`: sent back | Stop hook | `typed: strict run, the generic data item as a reason is sent back` |
| no section and no grant: today's behaviour | Stop hook | `typed: no section and no grant: BLOCKED owner: <text> stops as today`, plus every existing `guard:` case unchanged |
| `AGENTS_SUPERVISOR` set: no strict check here | Stop hook | `typed: AGENTS_SUPERVISOR set: no strict check here` |
| unreadable task file or `at grant check` timeout: fails open | Stop hook, chmod 000 file / copy of the hook next to a fake `bin/at` that runs `exec sleep 30` | `typed: an unreadable task file fails open`, `typed: an at grant check timeout fails open`, `typed: the at grant check is bounded` |

Tests outside the plan:
- `typed: a real stop the Owner only: line misses gets through after the cap`: the brief asks that the cap of 5 still lets such a stop through.
- `typed: strict run, WAITING is unchanged`: shows strict mode only touches BLOCKED.

Fixtures, all built inline in the test file, each under 10 lines:
- a git repo `strict-repo` holding STR-001 (with an `### Unattended run` section), STR-002 (empty file, plus a grant record written through `grants.record` into a temp `XDG_STATE_HOME`) and a plan `state.md` with `task_file:`;
- a `merge-pending/state.md` with 3 `Merge pending:` lines and 1 `Merged:` line;
- a fake plugin tree of 2 copied files plus a 3-line `bin/at`.

## What changed

The run guard now sorts `Run: BLOCKED` stops by reason, and all checks pass. I did not commit or stage anything.

- **Merges never stop a run, in any run, supervised or not.** If the BLOCKED text starts with `merge`, `owner: merge`, `owner-only: merge` or `code-repo merge`, or names a `…/pull/N` or `…/merge_requests/N` URL, the stop is sent back with the `at pr merge` / `at pr stack <url>` hint. It counts toward the send-back cap.
- **Strict mode.** A run is strict when an armed task's file has an `### Unattended run` section, or when `at grant show <TASK>` prints a `(merge: …)` or `(level: …)` source. For a `state.md` target, the guard reads the section from the plan named by `task_file:`, resolved from the root of the git checkout holding that `state.md`.
  - A strict run lets a stop through only as `owner-only: <item>`, and only when `at grant check owner-only` exits 0 against one of the tasks' `Owner only:` lines.
  - Anything else is sent back with the grant hint.
  - Strict mode is skipped when `AGENTS_SUPERVISOR` is set.
- **Failing open.**
  - Every `at` call goes through `timeout 5`.
  - An exit code other than 1 from `at grant check` lets the stop through.
  - An unreadable task file or a failed `grant show` does not make the run strict.
- **DONE notice.** When the run ends, the notice lists every `Merge pending:` URL with no `Merged:` line, across the run's state files. The title becomes `Run finished: <ids>(N merges wait for you)` and the status text holds the URLs.
- **Docs.**
  - `execute-plan/SKILL.md`: 4 net lines (now 428 lines).
  - `run-state.md`: a "Typed `BLOCKED` reasons" paragraph.
  - `unattended-run/SKILL.md`: the new default `Owner only:` line, plus a 5-line note. It says hub PRs are never listed, "code-repo merge" is never a stop, the owner confirms the line, and chat grants stay in the store only.

## Checks run

- `bash -n plugins/agents-core/hooks/run-guard.sh`: ok.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 592 passed, 0 failed.` (1m45s; all 21 new `typed:` cases pass). The doc edits came after this run, and test-hooks.sh does not read them.
- I tried to run `at grant check` by hand, but this repo's PreToolUse fence denied it. I did not route around it; the test file runs it through the hook instead. The generic-item send-back test shows the real `at grant check` returns exit 1 (no match), so the release test passing is a real match, not fail-open.

## For the reviewer

- **The merge pattern is broad on purpose.** It also catches stops like `owner: merge conflict…`, since a merge conflict is not an owner stop either. `merges` (plural) does not match.
- **Grant check covers task targets only.** A plan without the ledger has no task in `_todos/`, so no grant can be in force for it.
- **Task targets still need closeout before DONE.** A task target with every row committed stays open until it is archived, as before. Closeout already lists pending PRs. The DONE notice reads `docs/tasks_manager/_runs/<ID>/state.md` after the archive. Only `state.md` targets go to DONE right after the last commit with merges pending.
- **Long URL lists are cut.** The status text is capped at 300 characters, so many URLs get cut off. The count in the title stays exact.
- **The default `Owner only:` line no longer lists `push`**, following the plan's step 3.
- **The diff is about 210 lines without the run's `state.md`**, against a 200-line target. Of that, run-guard.sh is +124/-? and the tests +73.

## Status: DONE
## Summary: run-guard sends merge stops back (any run), makes a run with an `### Unattended run` section or a grant record strict so only a matched `owner-only:` item stops it (fails open), lists `Merge pending:` PRs in the DONE notice; docs and 21 tests added.
## Concerns: the merge-reason pattern is deliberately broad; task targets still need closeout before DONE (the DONE notice lists pending merges either way); the status text cap can cut a long URL list.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/references/run-state.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/unattended-run/SKILL.md
## Not checked: the full `run-all.sh` suite, per the brief; macOS without `timeout` (the `at` calls then run unbounded, like `sup_event`); the chmod-000 test is meaningless when run as root.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-3/report.md