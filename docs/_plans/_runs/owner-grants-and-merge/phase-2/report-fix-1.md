## Test plan (fix round 1)

| Finding | Lowest layer | Test name(s) |
|---|---|---|
| 1 hub identity | `at grant check hub` and `at pr merge` with stubbed `gh` (test-at.sh) | "at grant hub records the origin's host/owner/name", "…refuses a checkout with no origin…", "is_hub: a PR of the recorded repo -> hub", "…the same owner/name on another host -> not hub", "…a PR of another repo, whatever checkout it is checked in -> not hub", "…the supervisor profile's hub alone no longer makes a hub PR", "…a docs-only PR that does not touch docs/tasks_manager/ -> not hub", "pr merge: a code PR whose checkout's remote was repointed is not hub", "pr merge: a clean hub PR (recorded identity)…" |
| 2 merge recorded before follow-ups | test-at.sh | "gh pr view failing after the merge is no refusal", "… Merged: is still written", "… and the owner still notified" |
| 3 ledger prefixes | `test_task_brief.py` | `test_check_accepts_real_commit_and_ruling_lines`, extended with all five merge lines |
| 4 fence bypasses | hook payload (test-hooks.sh) | "merge fence: armed run denies: …" for awk, `sed e`, `echo \| bash`, `printf \| sh`, `$(echo merge)`, a backtick, `python3 -c subprocess`, `node -e … /merge`, `gh alias set`, `curl … $(gh auth token)`; allowed: grep for the words, `echo "gh pr merge" > notes.md` |
| 5 fork, hub `PR:` line, branch delete | test-at.sh | "a fork PR is refused", "a fork code PR is refused", "a hub PR with no PR: line is refused" |
| 6 merge method | test-at.sh | "the repo's default method (squash, with merge commits also allowed), on the url's host…" |
| 7 temporary worktree | test-at.sh | "the main checkout's HEAD is unchanged", "the temporary worktree is gone" |
| 8 lease exception | hook payload and test-at.sh | "stack lease: the exact form passes…", "--force", "+refspec", "a lease with another refspec", "no Stack: line", "the default branch", "an integration branch", "an unarmed session" (all denied); "pr stack --push: refused by the push hook without an armed run", "…the armed run's stacked branch is pushed with lease", "…origin has the rebased branch" |
| 9 hub wait, D6 refusal | test-at.sh | "a hub PR that turns green while polled merges", "a hub PR still pending after the wait is refused", "a hub refusal writes no Merge pending: (D6)", "…never notifies the owner (D6)" |
| 10 SKIPPED and NEUTRAL | test-at.sh | "all-skipped checks are refused", "a code PR with no checks is refused" |
| 11 GH_HOST | test-at.sh | the stub logs `GH_HOST=…`; asserted in the item 6 test |
| 12 grant scope, failed notice | test-at.sh | "Merged: names the grant", "a failed merge notice is noted in state.md" |
| 13 size | none needed | line count below |

There are no fixture files. The `gh` stub grew to about 20 lines: it now handles polling, a failing call after the merge, a repointed checkout via `.gh-repo`, and logs `GH_HOST`.

## What changed, by finding

1. **Hub identity.**
   - `grants.repo_identity()` parses https, ssh and scp remote URLs and PR URLs.
   - `set_hub` reads the origin remote's `host/owner/name` when the owner runs `at grant hub`, stores it in `hub.json` and prints it ("this repo (github.com/acme/hub) is the hub"). With no origin remote it refuses.
   - `hub_marked(pr_repo)` searches every `hub.json` for the PR URL's identity.
   - `is_hub(repo, files, state, pr_repo)`: the marker counts only on an identity match. The supervisor-profile clause is removed. The no-marker rule now also needs at least one file under `docs/tasks_manager/`, and `repo` may be None.
   - `at grant check hub` gains `--pr URL`.
   - `pr_merge` passes `repo_identity(url)`. `checkout_for` only locates a checkout now; it no longer decides hub.
2. **Merge recorded first.** `after_merge()` runs once `gh pr merge` returns 0. It writes `Merged: <url> <sha> <time> grant=<scope>` and sends the notice before anything else. The later steps (view, branch delete, worktree note) only report and never refuse.
3. **Ledger prefixes.** `LEDGER_PREFIXES` gains `PR:`, `Merge pending:`, `Merged:`, `Stack:` and `Verified:`, and the error message names them. `run-state.md` has one new paragraph on the merge lines.
4. **Fence.**
   - Rules:
     - `awk` and `sed` are no longer text tools;
     - no segment is skipped when the command runs `sh`, `bash`, `zsh`, `dash`, `ksh`, `python*`, `node` or `perl`;
     - a `$(` or backtick in a command with `gh api` is a hit;
     - `gh alias set` and `gh auth token` are hits;
     - inline `python* -c`, `node -e` or `perl -e` code naming `gh … pr … merge` or `/merge` is a hit.
   - The armed check is now `run_armed()` at the top of the hook, shared with item 8.
   - In practice: the new fence also denied my own `sed` edit of the test file, as it should; I used the Edit tool instead.
5. **Fork, hub `PR:` line, branch delete.**
   - `isCrossRepository` is checked on both paths; a missing value also refuses.
   - The hub path now needs a `PR:` line.
   - `reserved()` keeps a head branch that is the default, an integration or a protected branch.
   - The ref is percent-encoded in the API path.
   - The closeout docs say to record `PR: <url>` for the hub PR.
6. **Merge method.** It uses `viewerDefaultMergeMethod`, and falls back to merge, squash, rebase in that order only when that method is missing or not allowed.
7. **Rebase.** It runs in a `git worktree add` under a temporary directory, which is removed in a `finally`. A failed fetch refuses. `rebase --abort` runs only inside that temporary worktree.
8. **Lease exception.**
   - `check_push_segment` accepts exactly `git push --force-with-lease=<b>:<40-hex> origin <b>`, with the same `<b>` twice and no `..` or leading `-`.
   - `stack_lease_ok` then requires that this session's run is armed, that `<b>` is in a `Stack:` line of one of the marker's state files, and that `<b>` is not protected, not `origin/HEAD`, and not an integration branch from that checkout's `.config/repos.project.md`. `require_review` still applies.
   - `at pr stack --push` sends `CLAUDE_CODE_SESSION_ID` as the payload's `session_id` and pushes for real when the hook allows it. It refuses when origin has no branch to lease against.
9. **Hub wait.**
   - While checks are pending or mergeable is UNKNOWN, `at pr merge` polls a hub PR every 20 s for up to 600 s. `--wait-max S` changes the limit; `AT_PR_POLL_SECONDS` changes the interval, for tests.
   - A hub refusal prints the gate and exits 3. It writes no `Merge pending:` line and sends no notice.
10. **Checks.** A code PR needs at least one SUCCESS check; SKIPPED and NEUTRAL are ignored. The gates are computed once in `check_gates`.
11. **GH_HOST.** Every `gh` call runs with `GH_HOST` set to the PR URL's host.
12. **Notice failure.** `Run.notify` returns whether the event key exists, since `at notify` keeps the key only after a send that worked. On failure it appends `Note: merge notice failed for <url>`.
13. **Size of `pr_merge.py`: 442 lines before, 441 after.**
    - Cuts: the module docstring went from 16 to 4 lines. `git()` was removed; reads use `peer._git_out`. `integration_branches` and `guard_branch` were removed; `reserved()` reads the registry through `sup_workers._repos`. There is one `worktree_of` helper, one gate computation and one `defaultBranchRef` call per command, and `stack_line` is inlined.
    - Added by items 2, 5, 6, 7, 9, 11 and 12: the hub wait loop, `after_merge`, the temporary-worktree rebase, `reserved`, GH_HOST, the merge-method choice, and the notice check. These took back what the cuts saved.
    - I kept a small `git_ok()`, because `peer._git_out` returns None on empty output, so it cannot tell a silent success (`fetch -q`, `branch`) from a failure.

## Checks run

- `bash scripts/tests/test-at.sh`: `test-at: 541 passed, 0 failed`
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 522 passed, 0 failed.`
- `python3 -m unittest scripts/tests/test_task_brief.py scripts/tests/test_sup_ask.py`: `OK`
- `python3 scripts/build.py --check`: `build: ok`
- `py_compile` on the three Python files and `bash -n` on the hook: ok

## Notes for the reviewer

- The fence also denies agent Bash commands that edit source code mentioning these phrases (my `sed` edit of the test file, and a Python edit script naming `import grants`). Those are false denials, never passes; the Edit tool works.
- The no-marker hub rule still trusts the checkout's local identity (`gh repo view` in the ledger). The ruling accepts this; the plan's Risks entry is the orchestrator's.
- Rule change: the default branch is refused even when `agents.protectedBranches` does not list it, because the hook also reads `origin/HEAD`. If a clone has no `origin/HEAD`, only the protected list and the registry guard it.

## Status: DONE
## Summary: Fix round 1: all 13 findings addressed as ruled (hub identity in hub.json, merge recorded before follow-ups, ledger prefixes, fence bypasses, fork/hub `PR:`/reserved-branch guards, default merge method, temp-worktree rebase, stacked-lease push exception, hub wait with no owner involvement, SUCCESS-only CI, GH_HOST, notice-failure note); touched tests green.
## Concerns: none beyond the notes above. `pr_merge.py` went from 442 to 441 lines: the cuts offset the new behaviour rather than shrinking the file.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/references/run-state.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/git-discipline/references/autonomy-levels.md, /home/vi/work/repos/project_template/plugins/agents-tasks/skills/complete-task/SKILL.md, /home/vi/work/repos/project_template/scripts/tests/test-at.sh, /home/vi/work/repos/project_template/scripts/tests/test_task_brief.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
## Not checked: the full `run-all.sh` suite (left to the orchestrator); real `gh` behaviour (`viewerDefaultMergeMethod`, `isCrossRepository`, GH_HOST on GHE); shellcheck (not installed); the heredoc-into-shell fence form (not in the ruling; script and heredoc bodies remain the same-uid residual).
Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/report-fix-1.md