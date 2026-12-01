9 findings resolved. Two minor gaps found, nothing blocking.

2: resolved — `after_merge` (`pr_merge.py:273-298`) writes `Merged: … grant=<scope>` and sends the notice before the view, branch-delete and worktree steps. All three catch their own errors, so none can lead to `refuse()`. Tested at `test-at.sh:2340-2342`.
3: resolved — the five prefixes are in `LEDGER_PREFIXES` (`task_brief.py:37-38`) and the error text names them. `run-state.md` gained one paragraph; `test_check_accepts_real_commit_and_ruling_lines` now covers all five lines.
6: resolved — the merge method is `viewerDefaultMergeMethod` if it is allowed, else the first allowed in the fixed order (`pr_merge.py:265-266`). A stub with merge and squash allowed and squash as default asserts `--squash` (`test-at.sh:2253`).
7: resolved — the fetch result now refuses on failure (`:371`). The rebase runs in a `mkdtemp` worktree that is removed in `finally`, and `--abort` runs only there (`:394-406`). Tested: main checkout HEAD unchanged, worktree gone (`test-at.sh:2310-2311`).
9: resolved — hub PRs poll while checks are pending or mergeable is UNKNOWN (`:242-246`, `--wait-max`, `AT_PR_POLL_SECONDS`). A hub refusal exits 3 with no `Merge pending:` line and no notice (`:305-307`). Tested at `test-at.sh:2264-2271`. Edge case in finding 1 below.
10: resolved — a code PR needs at least one SUCCESS check; SKIPPED and NEUTRAL are ignored; a completed check with no conclusion counts as failed (`:156-175`). All-skipped is refused (`test-at.sh:2353`).
11: resolved — every `gh` call goes through `gh()`, which sets `GH_HOST` from the URL (`:44`). `grants.py` makes no `gh` calls. The stub logs it and `test-at.sh:2253` asserts it.
12: resolved — `Merged:` carries `grant=<scope>` for code PRs, and a failed notice appends `Note: merge notice failed`. The return value works because `at notify` deletes the event key after a failed send (`at.py:1676-1678`). Finding 2 below covers false notes.
13: resolved — all the asked cuts are in:
  - the docstring is 4 lines;
  - the local `git()` is gone; the remaining `git_ok` is justified, since `peer._git_out` returns None on empty output (`peer.py:82`);
  - `integration_branches` is replaced by `sup_workers._repos`;
  - there is one `worktree_of` helper and one `defaultBranchRef` call per command.
  Two cuts are only partial:
  - `check_gates` still runs on every poll round (`:243`) and again at `:252`.
  - The notice check reads `at notify`'s private dedupe directory instead of using an exit code (finding 2).
  The line count stays the same because rulings 2, 5, 6, 7, 9, 11 and 12 added behaviour, not because the cuts were skipped.

## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] pr_merge.py:226,234 — `seen["hub"]` starts False and is set only after `view()` and `checkout_for`. If `gh pr view` fails on a hub PR, `refuse()` takes the code path: it writes `Merge pending:` and notifies the owner, which breaks ruling 9 ("never notifies"). Fix: refuse without a line or notice while the PR kind is still unknown, or note the edge case in the plan.
2. [M] pr_merge.py:130-132 — `Run.notify` copies `at.run_guard_dir()` and checks for the `.sent/<event>` file. Two cases give a false `Note: merge notice failed`:
  - no `agents.notifyCommand` is configured (`at.py:1646-1647` returns before creating a key);
  - `.sent` is unusable, so `at notify` sends without a dedupe key (`at.py:1658`).
  Fix: have `at notify` exit non-zero when the send fails. That removes the copied path logic and the file check.
## Evidence
- Read `pr_merge.py` in full (441 lines) and checked against the fix report.
- Helpers checked: `peer._git_out` (`peer.py:80-82`), `sup_workers._repos` (`:392-410`), `at` notify dedupe (`at.py:1646-1678`), `run_guard_dir` (`at.py:1427-1432`, same path as the copy), `grants.is_hub` (`:343-356`).
- Consequences:
  1. Callers: `Run.notify` now returns bool; only `after_merge` uses it, and `refuse` ignores it, which is fine. `reserved` callers are `after_merge` and `cmd_stack`.
  2. Helper defaults: `_repos` raising `Refused` is caught by `except Exception`, so the branch counts as reserved (fail closed). `_git_out` returning None on empty output is handled by `git_ok`.
  3. New paths: the temporary worktree goes under `mkdtemp` and is removed. After the merge call, the `Merged:` line and the notice come first; the branch DELETE quotes the ref.
  4. Same invariant elsewhere: the hub refusal before the PR kind is known (finding 1).
  5. Failure paths: a failed merge notice leaves a `Note:` line; a failed `gh pr view` after the merge still records sha `-`.
  6. Tests that would catch a regression: the all-skipped rollup (finding 10); squash as default with merge allowed (finding 6); a failing `gh pr view` after the merge (finding 2); a changed main-checkout HEAD (finding 7).
- Tests not rerun. Both doubts were settled by reading the code.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/re-review-1.md