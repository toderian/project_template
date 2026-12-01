# Phase 2 findings, round 1

Sources: review-spec.md (FAIL), review-quality.md (FAIL), review-security.md (FAIL), and the
orchestrator's rulings on the implementer's concerns (state.md). Address every numbered item as its
Ruling says. The scope fence widens by: plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py,
plugins/agents-core/skills/execute-plan/references/run-state.md, and any test of task_brief.

1. [C] pr_merge.py:155 — the PR's repo is identified via `gh repo view` in a checkout, from agent-editable remotes/config, so a code PR can pass as hub. (security #1)
   Ruling: `at grant hub <path>` (owner command, Phase 1) also records the hub's `host/owner/name`, read at that moment and printed so the owner sees it; `hub.json` holds it. A PR is a marker-hub PR only when its URL's host/owner/name equals a recorded `hub.json` identity. The supervisor profile `hub` path alone no longer makes a hub PR (it only helps find the checkout). The no-marker rule (ledger repo, code elsewhere, docs-only) additionally requires the PR to change at least one file under `docs/tasks_manager/`; its residual (local identity) is accepted and goes into the plan's Risks. Tests: a code PR whose checkout's remote was repointed is not hub; hub.json identity match → hub.
2. [C] pr_merge.py:239-242,262 — after `gh pr merge` exits 0, a later failure goes to `refuse()`, so the "merged under grant" notice is lost. (quality #1)
   Ruling: as soon as the merge call returns 0, write `Merged: <url> <sha> <time> grant=<scope>` and send the granted-merge notice; only then do follow-up checks (branch delete etc.), whose failures are reported but never turn into a refusal. Test: `gh pr view` failing after the merge still notifies and writes `Merged:`.
3. [C] task_brief.py:37,304 — `PR:`, `Merge pending:`, `Merged:`, `Stack:`, `Verified:` lines fail `at task run-state check`. (quality #2, concern 1)
   Ruling: add the prefixes to `LEDGER_PREFIXES` and document them in execute-plan/references/run-state.md (one short paragraph). Test: a state.md with each line passes the check.
4. [I] block-dangerous-git.sh:328 — raw-merge fence bypasses: `awk`/`sed` skip, `echo … | bash`, `printf … | sh`, `$(echo merge)`, `python3 -c` subprocess, `gh alias set`, `curl` with `gh auth token`. (spec #3, quality #3, security #3)
   Ruling: drop `awk` and `sed` from TEXT_TOOL; never skip a segment when any segment of the command pipes into or runs `sh|bash|zsh|python*|node|perl`; treat `$(` or a backtick in the same command as `gh api … merge`-like text as a hit; deny `gh alias set` and `gh auth token` in armed runs; deny `python* -c`/`node -e` whose text holds `gh pr merge` or `/merge`. Tests for each listed form; `grep 'gh pr merge' file` and `echo "gh pr merge" > notes.md` stay allowed. Script files remain the accepted same-uid residual.
5. [I] pr_merge.py:245 — fork PRs are not rejected; the hub path has no `PR:` check; branch delete by name can hit a same-named base branch. (security #2)
   Ruling: refuse when `isCrossRepository` is true, on both paths. The hub path also requires a `PR: <url>` line in state.md (the closeout writes it when it opens the hub PR). Never delete a head branch that is the default, an integration or a protected branch; percent-encode the ref in the API path. Tests: fork PR refused; hub PR with no `PR:` line refused.
6. [I] pr_merge.py:215-219 — merge method is the first allowed in a fixed order, not the repo default. (spec #1)
   Ruling: use `viewerDefaultMergeMethod`; fall back to the fixed order only when it is missing or not allowed. Test with a stub where merge and squash are allowed and squash is the default.
7. [I] pr_merge.py:387-389 — `--rebase` on a branch with no worktree checks it out in the main code checkout; the fetch result is ignored. (quality #4) And :390 — `git rebase --abort` runs after any failure, which can abort a rebase the user had in progress. (security #7)
   Ruling: do the rebase in a temporary `git worktree add` (removed afterwards, also on failure), never in the main checkout; refuse if the fetch fails; abort only a rebase this command started in its own worktree. Test: the main checkout's HEAD is unchanged after `--rebase`.
8. [I] concern 3 — `at pr stack --push` is refused by the push gate.
   Ruling: add a narrow exception to block-dangerous-git.sh: allow exactly `git push --force-with-lease=<branch>:<sha> origin <branch>` (no other force flag, no refspec tricks) when this session's run is armed, `<branch>` appears in a `Stack:` line of that run's state.md, and `<branch>` is not the default, an integration or a protected branch. Everything else about force pushes stays denied. Tests: the exact form passes for a Stack: branch; `--force`, `+refspec`, a non-Stack branch, the default branch, and an unarmed session are denied.
9. [M] pr_merge.py — hub PR with pending checks or `mergeable: UNKNOWN` is refused and notifies the owner, against D6. (spec #2)
   Ruling: for a hub PR, wait (poll every 20 s, at most 10 min, `--wait-max` to change) while checks are pending or mergeable is UNKNOWN, then decide. A hub refusal never notifies the owner and never writes `Merge pending:` (D6: the owner does not manage hub PRs); it prints the gate and exits 3 so the closeout fixes and retries, then parks with a note. Test with a stub that turns green on the second poll (use a tiny poll interval in tests).
10. [M] pr_merge.py:34 — SKIPPED/NEUTRAL count as green. (security #5)
    Ruling: a code PR needs at least one SUCCESS check and none failed or pending; skipped and neutral are ignored. Test: all-skipped → refused.
11. [M] pr_merge.py:234 — gh calls ignore the URL host. (security #6)
    Ruling: run every gh call for a PR with `GH_HOST=<url host>` in its env. Test: the stub sees GH_HOST.
12. [M] pr_merge.py:120-128,287 — `at notify` return code ignored; `Merged:` lacks the grant scope. (quality #6)
    Ruling: covered by item 2's `grant=<scope>` field; when the notice fails, append `Note: merge notice failed for <url>` to state.md.
13. [I] size — pr_merge.py 442 lines, phase ~800 vs ~550. (quality #5)
    Ruling: apply the quality review's cuts: reuse `peer._git_out` instead of a local `git()`; reuse `sup_workers._repos` (or its reader) instead of `integration_branches`; one worktree-lookup helper; compute the check gates once in `merge_gated`; one `defaultBranchRef` call; cut the module docstring to 3-4 lines. Keep the real push (item 8 makes it reachable).

Accepted, no code change (into the plan's Risks by the orchestrator):
- security #4: a merge grant is tied to a task, and `code_repo:`/`PR:` lines are agent-written, so a grant for task T can merge any PR the agent attributes to T; verify and peer stamps are agent-writable too. The owner's controls are the grant, CI and the per-merge notice.
