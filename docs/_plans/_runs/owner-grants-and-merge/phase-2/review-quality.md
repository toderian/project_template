## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 6 (C:2 I:3 M:1)
1. [C] plugins/agents-core/lib/pr_merge.py:239-242,262 — the granted-merge notice can be lost. After `gh pr merge` exits 0, a `Fail` (follow-up `gh pr view` errors, or the PR is still `OPEN` behind a merge queue) goes to `refuse()`. That writes `Merge pending:` and sends a "waits" notice, possibly deduped, instead of `merged <url> under grant <scope>`. A later `at pr status` then writes `Merged:` with no notice, so the forged-grant signal is gone. Fix: send the notice (and write `Merged:` with the scope) as soon as the merge call returns 0, then check.
2. [C] plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py:37,304 — `Merge pending:`, `Merged:`, `Stack:` and `PR:` lines, appended at EOF by `Run.append`, are errors for `at task run-state check`. `task_run.py:792` runs that check after every phase, so one refused merge fails the next phase gate. The report admits it (concern 1), but the phase cannot ship without the prefix fix.
3. [I] plugins/agents-core/hooks/block-dangerous-git.sh:329-336 — the `TEXT_TOOL` skip opens bypasses. Tested with session marker `sid1` armed: `echo gh pr merge 1 | bash`, `printf '…' | sh` and `awk 'BEGIN{system("gh pr merge 1")}'` all exit 0, while plain `gh pr merge 1` exits 2. The seed `ask` rule does not match these either, and no test covers them.
4. [I] plugins/agents-core/lib/pr_merge.py:387-389 — `--rebase` on a branch that no worktree has checked out runs `git rebase --onto … <branch>` in the main code checkout. That switches its HEAD to the stacked branch and leaves it there, under the feet of the owner or a sibling session. The `fetch` result at :385 is also ignored, so the rebase can land on a stale `origin/<default>`.
5. [I] plugins/agents-core/lib/pr_merge.py — flagged (442 lines, phase about 800 vs the ~550 ceiling). The report names the overage (concern 6) but proposes no cuts. Concrete cuts, about 60-80 lines:
   - (reuse) `git()` duplicates `peer._git_out` (peer.py:80).
   - (reuse) `integration_branches` (:339-348) duplicates `sup_workers._repos` (sup_workers.py:390), the stated "one reader" of `repos.project.md`.
   - (shrink) the worktree lookup appears twice (:249-251, :387-388); make it one helper.
   - (shrink) the hub check-gate lines (:277-279) repeat `code_gates` :220-224; compute them once in `merge_gated`.
   - (shrink) the `defaultBranchRef` call is made twice (:352, :384).
   - (yagni) the real push after the gate (:406-408) cannot run today, because the hook denies every `--force*`. Print the command the owner runs instead.
   - (shrink) the 16-line module docstring restates the plan.
6. [M] plugins/agents-core/lib/pr_merge.py:120-128,287 — the `at notify` return code is ignored, and the `Merged:` line leaves out the grant scope. If the notice fails, nothing persisted shows that a grant was used.

## Evidence
- Fence bypass: ran the hook with jq payloads and a scratch `AGENTS_RUN_GUARD_DIR` (results in finding 3).
- Ledger key: `grants.effective(run.ledger, …)` at :213 matches the Phase 1 ruling. Merges are pinned with `--match-head-commit` (:239). `gh` missing, failing or returning non-JSON becomes `Fail`, so the command refuses (fails closed).
- State added: hook `MERGE_HIT`, `ARMED`, `SID`; notice keys `merge-<sha1>` and `merged-<sha1>`; state lines `Merge pending:`, `Merged:`, `Stack:`. Each traces to a plan step. `ARMED` is not cleared first, so an inherited env var can only cause a false deny.
- Test plan: every row maps to named tests; no fixture files; tests are about 24% of the lines, so no ratio flag. The hook tests stay at the payload layer and are not repeated in test-at.sh.
- Consequences 1: `_code_elsewhere` keeps its behaviour on top of `run_repos` (grants.py:314). Adding `allow` to `MANAGED_PERMISSION_LISTS` reaches `merge_settings_json` (at.py:421, union) and the doctor checks (at.py:749 and :950). Existing repos only get a WARN until they run `at init`.
- Consequences 2: `is_hub` returns true for any repo with a marker, whatever its files. `peer.required` and `_git_out` return None on error, so a missing stamp fails closed.
- Consequences 3: new paths write `Merge pending:`, `Merged:` and `Stack:` lines that the validator rejects (finding 2). They also run `gh api -X DELETE` on the head ref, change the checkout HEAD (finding 4) and send `at notify`.
- Consequences 4: the other path that can drop the grant notice is a gh failure after the merge (finding 1). `record_merged` skipping the notice is correct for merges the owner made.
- Consequences 5: refusal text is the first line of gh stderr, cut to 200 chars and stripped to printable characters, then written to state.md and the notice. No secret source found.
- Consequences 6: "one notification per PR" fails if the event key changes per call. Nothing fails for an `echo … | bash` fence bypass, and no test makes `gh pr view` fail after the merge.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/review-quality.md