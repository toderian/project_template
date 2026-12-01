All 10 fix items are applied and `test-hooks.sh` passes: 610 passed, 0 failed. Nothing is committed or staged.

## Fix items

1. **spec C1: done.**
   - **How:** `run_guard_open` in `hooks/lib/run-open.sh` now counts a task target as finished when every row is `committed`, its `state.md` has a `Merge pending:` PR with no `Merged:` line, and the task file has an `Awaiting merge:` line. Because the check lives in `run_guard_open`, SessionStart and Stop give the same answer.
   - **Shared code:** the pending-URL logic moved into `run-open.sh` (`pending_merge_urls`), and the guard's DONE notice uses it.
   - **Docs:** execute-plan step 8 now says closeout writes `Awaiting merge: <url> …` and keeps the task `in_progress` in `_todos/`. `run-state.md` was updated to match.
   - **Tests:** `typed: a task target awaiting only the owner's merges is DONE`, `typed: its DONE notice lists the PR`, `typed: ... with the url in the body`, `typed: once the PR is merged the task still needs its closeout (sent back)`, `typed: a pending merge without the Awaiting merge: line keeps the task open`.
2. **quality I1: done.** A strict task with no `Owner only:` line (section without the line, or a grant record alone) is matched against the unattended-run default line. Test: `typed: a strict task with no Owner only: line uses the default line (deploy is let through)`.
3. **quality M3 (order): done.** The order is now: leading merge word, then the owner-only match (strict runs only), then the PR URL, then the strict send-back. Tests: `typed: an owner-only item that names a PR url is matched before the url`, `typed: a code-repo merge item of the Owner only: line is still a merge`.
4. **quality M3 (merge conflict): done.** A leading "merge conflict" is no longer treated as a merge stop. Test: `typed: a merge conflict is not a merge stop`.
5. **quality M4: done.**
   - In a strict run, the closing "End the turn only with…" list shows `Run: BLOCKED owner-only: <one whole item…>` instead of the generic line. The strict hint no longer repeats it.
   - A send-back with no `Run:` line now also checks for strict mode (at most once per stop).
   - Tests: `typed: a strict send-back shows the owner-only form, not the generic one`, `typed: a strict run sent back for a missing Run: line shows the owner-only form`, `typed: a run that is not strict keeps the generic form`.
6. **quality M5: done.** Both cap-loop calls now run under `env -u AGENTS_SUPERVISOR`.
7. **security F3: done.**
   - The stop goes through only on exit 0 (match) or 124/127 (timeout or missing `at`). Any other exit counts as no match.
   - An item over 300 characters is not checked at all, so the stop is sent back.
   - Tests: `typed: an at grant check that fails (not 124 or 127) is no match: sent back`, `typed: an owner-only item over 300 characters gets no match`.
8. **security F4: done.** `read_capped` reads a file only when it is a regular, readable file, and only its first 1 MiB (`head -c 1048576`). It is used for the task and plan files, the `task_file:` frontmatter, the state files read for merges, and the `Awaiting merge:` check. Test: `typed: a FIFO task file is not read`.
9. **security F5: done.** The DONE list keeps only tokens matching `^https://[^/[:space:]]+/[^[:space:]]+/(pull|merge_requests)/[0-9]+$`. Test: `typed: the DONE list keeps only PR-url tokens` (a `file:///…` entry and a `pull/10?x=1` entry are both dropped).
10. **spec M3: done.** A fake `bin/at` makes `grant show` sleep. Tests: `typed: an at grant show timeout fails open (not strict, the stop goes through as today)`, `typed: the at grant show is bounded`.

**Ruling F1/F2:** I added one Risks bullet to `docs/_plans/owner-grants-and-merge.md`, "Strict mode is a nudge, not a lock".
**Ruling spec M2:** no change, as designed.

## Checks
- `bash -n` on `run-guard.sh` and `lib/run-open.sh`: ok.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 610 passed, 0 failed.` (rc=0, real 1m57.6s). This includes all 21 earlier `typed:` cases.

## For the reviewer
- **Slower send-backs.** Every send-back without a declaration in an unsupervised run now runs the strict check. That adds one `at grant show` call per armed task, capped at 5 s. The suite took about 12 s longer and is now close to 2 minutes.
- **Old state-file reads unchanged.** `first_open_row` in `run-open.sh` still reads state files directly. F4's capped reads cover only the reads added in this phase.

## Status: DONE
## Summary: Applied all 10 fixes from findings-1: task targets that only await the owner's merges end as DONE (shared in run-open.sh), default `Owner only:` line, owner-only match checked before the PR URL, merge-conflict exclusion, owner-only form shown in strict send-backs, tighter fail-open and file reads, PR-url filter on the DONE list, grant-show timeout test, Risks bullet added.
## Concerns: strict check now runs on every unsupervised send-back (one `at grant show` call per task, capped at 5 s); test-hooks.sh is near 2 minutes.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/lib/run-open.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/references/run-state.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/unattended-run/SKILL.md, /home/vi/work/repos/project_template/docs/_plans/owner-grants-and-merge.md
## Not checked: full run-all.sh (per brief); run-guard-remind.sh has no test of its own for the new finished case (it shares `run_guard_open`); macOS without `timeout`.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-3/report-fix-1.md