## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:0 I:1 M:2)
1. [I] plugins/agents-core/lib/pr_merge.py:215-219 (`do_merge`): Step 1 says to merge "with the repo's default method". The code instead takes the first allowed method in a fixed order: merge commit, then squash, then rebase. So a repo that allows merge commits and squash, with squash as its default, gets a merge commit. GitHub exposes the default as `viewerDefaultMergeMethod`, which `gh repo view --json` can return. The same choice applies to code merges. The test only passes because the stub sets `mergeCommitAllowed:false` (test-at.sh, stub `repo view`).
2. [M] pr_merge.py:265-268 (`merge_gated`, hub branch): a hub PR is also refused while a check is pending or `mergeable` is UNKNOWN. Step 1 only requires "no conflicts and no failed check". A hub PR checked right after a push will often be UNKNOWN or pending. It then gets a `Merge pending:` line and an owner notification, which D6 wants to avoid ("i don't wanna be bothered"). The fail-closed rule ("CI unknown") makes this defensible, but the docs should name it, or the closeout retry should wait for the checks.
3. [M] plugins/agents-core/hooks/block-dangerous-git.sh:328-331: the fence skips any segment whose first word is `awk` or `sed`. In an armed run, `awk 'BEGIN{system("gh pr merge 5 --squash")}'` gets past the fence, and so does `sed`'s `e` command. Step 4 says the raw merge is denied. Drop `awk` and `sed` from `TEXT_TOOL`; leaving them in avoids only a false denial, never a pass.
## Evidence
- Step 1, hub: the marker or profile check runs before any file check. The file list counts only when `changedFiles == len(files)` (pr_merge.py:262). Without a local checkout, `hub=False`, so the PR takes the code gates (fail closed). The remote branch is deleted with `gh api -X DELETE`. A branch checked out in a worktree is named in the output (pr_merge.py:226-231).
- Step 1, code gates (pr_merge.py:198-214):
  - grant: `grants.effective(run.ledger, …)`, under the ledger key (Phase 1 ruling);
  - repo: must be one of `run.allowed()`;
  - a `PR:` line in state.md;
  - CI: at least one check, none red, none pending;
  - stamp: `peer.required` → `fetch` → `stamp_ok` against `baseRefName`;
  - verify: the last `### … - Verification` entry must say PASS, matching the heading verify-task writes. Without a task file, `Verified: PASS <ISO>` must be newer than the head's `committedDate`.
- Merged and refused: `Merged:` is appended on success. A refusal appends `Merge pending:` (deduped) and calls `at notify` with event `merge-<sha1>` and a fixed session per state file; at.py:1649 dedupes by exclusive create. A granted code merge notifies "merged <url> under grant <scope>". An owner merge seen by `merge` or `status` writes `Merged:`, and `pending()` then drops the PR.
- Fails closed: missing `gh`, nonzero exit, a non-dict or unparseable JSON reply, and missing fields all raise `Fail`. `cmd_merge` turns that into a refusal with exit 3. Tests cover no `gh` and unparseable JSON.
- Step 2: `stack <url> --branch` creates the branch at `headRefOid` in the code checkout and writes `Stack:`. It prints `gh pr create --base <pr branch>`. `--rebase` runs `git rebase --onto origin/<default>`. `--rebase` and `--push` refuse a branch with no `Stack:` line, and `guard_branch` refuses the default, integration and protected branches. The push goes through the hook (concern 3, known). That the supervisor stacks packs is tested in Phase 4 (context only).
- Step 3: the execute-plan closeout paragraph and complete-task 6a open the hub PR, merge it, retry once, then park. They list pending PRs and do not archive while `at pr status` exits 3. The status wording deviates from the plan (concern 2, known).
- Step 4: `run_guard_armed` (run-open.sh:50) looks up the marker by `session_id` and skips runs marked DONE. `AGENTS_SUPERVISOR` counts as armed. If the lib is missing, the marker file alone counts. The denial message points to `at pr merge`. `at pr merge …` itself does not match `GH_MERGE`.
- Step 5: the seed has the three `at pr` allow rules and keeps the `Bash(gh pr merge*)` ask rule (seed/settings.json:37). `MANAGED_PERMISSION_LISTS` now includes `allow`, so `at init` copies those rules into existing settings.
- Step 6: the new Merges section in autonomy-levels.md has all three bullets (hub, code needs a grant, pending never stops the run). The exclusions link to it, and git-discipline/SKILL.md points there.
- stamp_ok (peer.py): it reads the same sha → patch → first-parent stamps as `require_review`, and the format is unchanged. It checks the merge-base against the PR base, not the protected list, as the plan asks. `_diff_patch_id` is shared with `patch_id`.
- Plan checks: each Phase 2 check maps to a test-at.sh or test-hooks.sh test (report table checked against the test diff). The hub test uses the owner marker (`pr_owner hub`), as the plan requires.
- Constraints: stdlib only; I found no downstream project names in the diff.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/review-spec.md