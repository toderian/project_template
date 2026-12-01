# Phase 4 findings, round 1

Sources: review-spec.md (PASS), review-quality.md (PASS), review-security.md (PASS). Every verdict
is PASS, but the important findings get one fix round.

## Fix
1. Security I1 and quality I3: one parser for `Merge pending:`.
   - Add a pure helper in pr_merge.py (text -> {url: branch}). It keeps a line only when:
     - the URL fullmatches `pr_merge.URL`;
     - the branch passes `pr_merge.plain_branch`;
     - the URL has no `Merged:` line.
   - Use the helper in `Run.pending` and in `sup_workers.pending_merges`.
   - `stack_hint` puts only validated tokens into the child prompt.
   - Test: an injected URL or branch (`$(...)`, `;`) never reaches the prompt and does not free the child.
2. Quality I1: `stack_hint` falls back to the run's state.md in the hub (`docs/tasks_manager/_runs/<ID>/state.md`) when the worktree is gone after `at sup land`. Test that case.
3. Quality I2: `owner_only_line` uses `sup.unattended`, so a child inherits its parent's `### Unattended run` section, and falls back to DEFAULT_OWNER_ONLY only when neither has a line. Test a child with a Parent row.
4. Spec I1: the tick's `at pr merge` line in LEVEL_RULES names `--state <hub>/docs/tasks_manager/_runs/<TASK>/state.md`, so the command can work from the conf dir. The text also applies at strict (hub merges are not level-gated): add a strict hub-merge sentence only if it keeps the strict prompt unchanged, otherwise leave strict alone and note it.
5. Security M2: the guard, or `pr_merge.Run`, refuses a `--state` whose `_runs/<ID>/` differs from `--task`.
6. Security M3: the `pr-url` class refuses `.` and `..` as owner or repo segments.
7. Security M4: `--wait-max` is capped at 3600.
8. Quality M4: in sup_ask, run the merge-word check after the Owner-only match, so an `Owner only:` item that starts with "merge" (for example "merge conflicts in …") still escalates.
9. Quality M5: one equality test showing the strict `_prompt` equals today's join (TICK_RULES plus events, no level keys).
10. Quality M6: tests for:
    - a merge refused at full;
    - data-loss allowed through at decide;
    - a `Merge pending:` line with no branch token, which is ignored.

## Rulings
- Ruling: phase 4 security M5 (the level tag in a tick answer is prompt-only). The tick deciding was already prompt-only before this phase; enforcing it in `at sup answer` is out of scope. Residual, listed with the plan's same-uid and agent-text risks.
- Ruling: phase 4 quality I3, DEFAULT_OWNER_ONLY copied between run-guard.sh and sup_ask.py. Add one test in test-at.sh that greps both and asserts they are equal. No new shared file.
- Ruling: phase 4 spec M2 (`ready --pack` prints nothing when nothing is set). Documented deviation, kept for the existing empty-stderr contract.
