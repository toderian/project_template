## Test plan (fix round 2, with the 2b adjustment)

| Finding | Lowest layer | Tests |
|---|---|---|
| 1 ref-path aliasing | hook payload (test-hooks.sh); `at pr stack` (test-at.sh); a real bare remote (scratchpad probe) | "stack lease: a full ref name of the default branch is denied", "stack lease: heads/<default> is denied"; "pr stack: refuses the ref path or symbolic name $b" for `refs/heads/main`, `heads/main`, `origin/main`, `HEAD`, `@` |
| 2 command built from a variable (2b scope) | hook payload | denied: "merge fence: armed run denies: g=gh; $g pr merge 1", "…: gh api -X PUT repos/o/r/pulls/1/merg${x}e", "…: a variable in command position" (`g=gh; ${g} api -X PUT "$p"`); allowed: "merge fence: a gh command with a variable argument stays allowed: …" for `gh pr view "$url"`, `gh pr create --base "$b"`, `gh run view $id`, and "…: at pr merge with a variable url stays allowed" |
| 3 unknown push dir / no origin/HEAD | hook payload | "stack lease: an unknown push directory (cd /tmp) is denied", "stack lease: a checkout with no origin/HEAD is denied" |
| 4 refusal before the PR kind is known | test-at.sh | "pr merge: a gh failure before the kind is known is refused", "… exits 3", "… writes no Merge pending:", "… sends no notice" |
| 5 notify exit code | test-at.sh | "at notify exits 1 when the configured command fails", "at notify exits 1 after a timeout", "at notify --event exits 0 for an event sent earlier", "pr merge: merges with no notify command configured", "pr merge: no notify command configured is no failed notice" |

No new fixture files. Fixture edits:
- **test-hooks.sh:**
  - `LS_REPO` gets a commit and an `origin/HEAD`.
  - A second repo, `lease-code-nohead`, has no `origin/HEAD`.
  - The `Stack:` lines also name `refs/heads/main` and `heads/main`.
- **test-at.sh:**
  - The fixture runs `git remote set-head origin main`.
  - It adds `PR:` lines for 27 and 30.
  - `PR_NOTE` now uses `-` instead of `:-`, so an empty value means "no notify command".

## Changes (round 2)

1. **Ref-path aliasing [C].**
   - **Hook:** a new `plain_branch` refuses `refs/*`, `heads/*`, `remotes/*`, `origin/*`, `-*`, `HEAD` and `@`. It also requires that `git check-ref-format --branch <b>` prints the name back unchanged.
   - `stack_lease_ok` calls it first, so the name it compares with the default, protected and integration lists is always the short name.
   - **`pr_merge.py`:** `plain_branch()` mirrors the hook and replaces the old regex in `cmd_stack`.
   - **Real bare remote** (`/tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/lease-probe.sh`):
     - `refs/heads/main` gives hook rc=2.
     - `heads/main` gives hook rc=2.
     - origin's `main` is unchanged.
     - `next` gives rc=0, and the real push reports `next -> next (forced update)`.
2. **Command built from a variable.** See 2b below for the final rule.
3. **Unknown push directory.** `stack_lease_ok` refuses when `PUSH_DIR_KNOWN` is empty or `origin/HEAD` does not resolve in the push directory. The deny message names `git remote set-head origin --auto`.
4. **Refusal before the kind is known.** `seen["hub"]` starts as `None`. Any refusal while it is not `False` takes the no-owner path: it prints `(kind unknown)`, exits 3, writes no `Merge pending:` line and sends no notice.
5. **Notify exit code.**
   - `at notify` exits 1 when a configured command fails, times out or cannot start.
   - It exits 0 when the send works, when the event was sent earlier, or when no command is configured.
   - `Run.notify` uses only the exit code; the copied run-guard path code is gone.

`pr_merge.py` went from 441 to 449 lines.

## 2b adjustment (orchestrator ruling on item 2)

A variable alone with a bare `gh` no longer triggers a denial. A command holding a `${` or `$name` is a hit only when it also holds one of:
- `pr merge`;
- `/merg`;
- `merg` after `gh api` on the same segment;
- a variable as the first word of a segment.

```bash
has "$VAR_TEXT" '\$(\{|[A-Za-z0-9_])' \
  && has "$VAR_TEXT" "pr[[:space:]]+merge|/merg|${GH}api.*merg|^[[:space:](]*\\\$(\\{|[A-Za-z0-9_])" && MERGE_HIT=1
```

- **The gated command:** `at pr merge` is now rewritten to the single word `at-pr-merge` before matching, instead of being dropped.
  - Dropping it left `$URL` as the first word, which the command-position rule then denied.
  - The new test for `at pr merge "$URL"` caught this.
- **Tests:** both item 2 denial tests are kept. I added the three allowed cases from the ruling and one command-position denial that uses no merge word.

## Checks run
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 533 passed, 0 failed.` (2b run: test-hooks.sh only, as instructed)
- `bash -n` on the hook: ok
- Earlier in round 2, before 2b:
  - test-at.sh: `553 passed, 0 failed`
  - test_run_watch: 44 tests OK
  - test_sup_ask and test_sup_watch: 82 tests OK
  - `py_compile`: ok
  - `build.py --check`: ok

## Notes for the reviewer
- **Watcher retry:** `run_watch.py` records a once-only event as sent only when `at notify` exits 0. A failed send is now retried on the next tick (default 600 s) instead of being marked as sent. `run_watch.py` is outside my scope and unchanged.
- **Stacked push needs `origin/HEAD`:** `at pr stack --push` now fails in a clone without `origin/HEAD` until someone runs `git remote set-head origin --auto`.
- **Remaining false denials:** an armed-run command that has a variable plus `pr merge` or `/merg` anywhere in it is still denied. This fails closed.

## Status: DONE
## Summary: Round 2 plus 2b. The lease exception and `at pr stack` accept only plain branch names (verified on a real bare remote). A merge command built from a variable is fenced without blocking ordinary `gh … "$var"` commands. The lease needs a known push directory and an `origin/HEAD` that resolves. A refusal before the PR kind is known has no owner side effects. `at notify` exits 1 on a failed send, and `Run.notify` uses that code.
## Concerns: run_watch retries a failed once-only notice on its next tick, a behaviour change from the new exit code; run_watch.py itself is untouched.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/scripts/tests/test-at.sh
## Not checked: test-at.sh was not re-run after 2b (2b touched only the hook fence and test-hooks.sh, as instructed). Also not run: the full `run-all.sh`, real `gh`, and shellcheck (not installed).
Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/report-fix-2b.md