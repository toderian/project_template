# Phase 3 findings, round 1

Sources: review-spec.md (FAIL), review-quality.md (PASS), review-security.md (PASS).

## Fix
1. spec C1. When a task target has every phase committed and only pending merges are left, the run ends as DONE.
   - Closeout (execute-plan step 8, D7) writes an `Awaiting merge: <url> …` line in the task's Execution log and leaves the task in `_todos/` as `in_progress`.
   - The guard treats a task target as finished when its run state.md has every row `committed`, it holds at least one `Merge pending:` url that has no `Merged:` line, and the task file has an `Awaiting merge:` line.
   - The DONE notice lists those PRs, as it already does for state targets.
   - Put this in `run_guard_open` (hooks/lib/run-open.sh), or wherever closeout is decided, so SessionStart and Stop agree.
   - Test it with a task target.
2. quality I1. A strict task with no `Owner only:` line matches against the default line from unattended-run ("code-repo merge (unless granted), release, deploy, anything that loses data or evidence"). Add a test where the run is strict only through a grant record and an `owner-only: deploy` stop is let through.
3. quality M2. Test the owner-only match before the PR-URL branch. The leading merge-word branch still comes first, so a `code-repo merge` item can never be let through as owner-only.
4. quality M3. `merge conflict` is not a merge stop: drop it from the merge pattern, and add a negative test.
5. quality M4.
   - In a strict send-back, replace the generic `Run: BLOCKED <what only the owner can decide>` line with the `owner-only: <item>` form.
   - Show that form too when a strict run is sent back for a missing Run: line.
6. quality M5. The cap loop test runs under `env -u AGENTS_SUPERVISOR`, like `typed_hook` does.
7. security F3.
   - Fail open only on exit 124, 126 or 127 from `timeout`/exec where the cause is the harness. Better: fail open on 124 and 127 only, and treat any other exit except 0 as no match.
   - Cap the reason item at 300 characters before calling `at`. A longer one gets no match, so it is sent back.
8. security F4. Read a task, plan or state file only when `[ -f ] && [ -r ]`, and through `head -c 1048576`.
9. security F5. The DONE list keeps only tokens that match `^https://[^/[:space:]]+/[^[:space:]]+/(pull|merge_requests)/[0-9]+$`.
10. spec M3. Add a test where `grant show` times out (non-strict, the stop is let through as today).

## Rulings
- Ruling: security F1, F2 (a strict run can still stop through WAITING, through a self-written `Owner only:` line, or after the cap of 5) are accepted residuals. The strict check is a nudge in the same-uid model. Add one Risks bullet to the plan saying so. Requiring WAITING to name a live job is out of scope (no job registry).
- Ruling: spec M2 (a state target cannot become strict from a grant record). As designed: a grant names a task, and a plan with no ledger has none.
