## Test plan (fix round 2)

| Finding | Lowest layer | Tests |
|---|---|---|
| 1 ref-path aliasing | hook payload (test-hooks.sh); `at pr stack` (test-at.sh); real bare remote (scratchpad probe) | "stack lease: a full ref name of the default branch is denied", "stack lease: heads/<default> is denied"; "pr stack: refuses the ref path or symbolic name $b" for `refs/heads/main`, `heads/main`, `origin/main`, `HEAD` and `@` |
| 2 variable-built merge | hook payload | "merge fence: armed run denies: g=gh; $g pr merge 1", "…: gh api -X PUT repos/o/r/pulls/1/merg${x}e"; must stay allowed: "merge fence: at pr merge with a variable url stays allowed" |
| 3 unknown push dir / no origin/HEAD | hook payload | "stack lease: an unknown push directory (cd /tmp) is denied", "stack lease: a checkout with no origin/HEAD is denied" |
| 4 refusal before the PR kind is known | test-at.sh | "pr merge: a gh failure before the kind is known is refused", "… exits 3", "… writes no Merge pending:", "… sends no notice" |
| 5 notify exit code | test-at.sh | "at notify exits 1 when the configured command fails", "at notify exits 1 after a timeout", "at notify --event exits 0 for an event sent earlier", "pr merge: merges with no notify command configured", "pr merge: no notify command configured is no failed notice"; the existing "a failed merge notice is noted in state.md" still passes |

There are no new fixture files. Fixture edits:
- **Hook fixture:** `LS_REPO` gets a commit and an `origin/HEAD`. A second repo, `lease-code-nohead`, is added. The `Stack:` lines now also list `refs/heads/main` and `heads/main`.
- **test-at fixture:** it runs `git remote set-head origin main`, because a clone of an empty bare repo has no `origin/HEAD`. It also adds `PR:` lines for 27 and 30. `PR_NOTE` now uses `-` instead of `:-`, so an empty value means "no notify command".

## Changes

1. **Ref-path aliasing [C].**
   - **Hook:** new `plain_branch` function. A name is refused if it starts with `refs/`, `heads/`, `remotes/`, `origin/` or `-`, or is `HEAD` or `@`. It must also satisfy `git check-ref-format --branch <b>`, and that command must print the name back unchanged.
   - `stack_lease_ok` calls `plain_branch` first. Because of that, the name it compares with the protected list, `origin/HEAD` and the integration list is already the short name.
   - The old inline `..` and `-*` checks are gone; `plain_branch` covers them.
   - **`pr_merge.py`:** `plain_branch()` mirrors the hook and replaces the old regex in `cmd_stack`.
   - **Real-remote check** (`/tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/lease-probe.sh`): bare origin, clone with `origin/HEAD`, armed session, `Stack:` lines for `refs/heads/main`, `heads/main` and `next`, and a local `main` that differs from origin.
     - `refs/heads/main` → hook rc=2.
     - `heads/main` → hook rc=2.
     - origin's `main` is unchanged.
     - `next` → hook rc=0, then a real push: `+ d3d90b4...05c6f8c next -> next (forced update)`.
2. **Variable-built merge.** The hook now has a `VAR_TEXT` check. In an armed run, a command is a hit when it holds `${` or `$name` together with `gh`, `pr merge` or `/merg`.
   - The gated command `at pr merge <url>` is removed from the text before matching. Without that, `at pr merge "$URL" --task T` would be denied.
   - `$0`–`$9` are also counted as `$name`.
   - **False denials:** the new rule denied one of my own `sed` edits of test-at.sh in this round (`pr merge` plus `$PR_STATE` in the same command). It fails closed. Commands such as `gh pr view "$url"` in an armed run are now denied too.
3. **Unknown push directory.** `stack_lease_ok` now refuses when `PUSH_DIR_KNOWN` is empty or when `origin/HEAD` does not resolve in the push directory. The deny message points to `git remote set-head origin --auto`.
4. **Refusal before the kind is known.** `seen["hub"]` starts as `None`. `refuse()` takes the no-owner path whenever the value is not `False`, and prints `(kind unknown)` or `(hub)`. It exits 3 with no `Merge pending:` line and no notice.
5. **Notify exit code.**
   - `at notify` now returns `1` when a configured command fails, times out or cannot start.
   - It returns `0` when the send works, when the event was already sent, or when no command is configured.
   - `Run.notify` uses only the exit code; the copied run-guard path code is gone.

`pr_merge.py`: 441 → 449 lines (adds `plain_branch`; `notify` is 3 lines shorter).

## Checks run
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 529 passed, 0 failed.`
- `bash scripts/tests/test-at.sh`: `test-at: 553 passed, 0 failed`
- `python3 -m unittest scripts/tests/test_run_watch.py`: `Ran 44 tests … OK`
- `python3 -m unittest scripts/tests/test_sup_ask.py scripts/tests/test_sup_watch.py`: `Ran 82 tests … OK`. These were run because the `at notify` exit code changed.
- `py_compile` on pr_merge.py and at.py, `bash -n` on the hook, and `build.py --check`: ok.

## Notes for the reviewer
- **Run-watcher change:** `run_watch.py` already records a once-only event as sent only when `at notify` exits 0. A failed send used to be marked sent and never retried. Now it is retried on the watcher's next tick (default 600 s). That is outside my scope fence, and I left it unchanged. The `at notify` docstring describes the new behaviour.
- **Hooks:** `run-guard.sh` and `owner-grant.sh` start `at notify` detached and ignore its exit code. sup_watch and sup_ask read the code but do not act on it.
- **Clones without `origin/HEAD`:** `at pr stack --push` now fails in such a clone until someone runs `git remote set-head origin --auto`. The hook's deny message says so.

## Status: DONE
## Summary: Fix round 2: lease exception and `at pr stack` accept only plain branch names (verified on a real bare remote); variable-built merges fenced; lease refused without a known push directory and a resolvable `origin/HEAD`; refusal before the PR kind is known writes no line and sends no notice; `at notify` exits 1 on a failed configured send and `Run.notify` uses that code. Touched tests green.
## Concerns: run_watch now retries a failed once-only notify on its next tick (behaviour change via the `at notify` exit code; run_watch.py untouched). The item 2 rule also denies harmless armed-run commands that mix `$var` with gh or merge words (fails closed).
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/scripts/tests/test-at.sh
## Not checked: the full `run-all.sh` suite (left to the orchestrator); real `gh`; shellcheck (not installed).
Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/report-fix-2.md