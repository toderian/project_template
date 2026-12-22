## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: FAIL
Quality: FAIL
## Findings: 11 (C:2 I:5 M:4)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-4/review.md

1. [C] (diff) pr_merge.py:541-544, 620. With `push.default=upstream` and `feat` tracking `origin/main`, `git push -u origin feat` pushes to `main`. The hook checks only `feat` and allows it. Fix: always push `branch:refs/heads/<dst>`; add a test with that config (the test at test_pr_flow.py:252 passes despite this).
2. [C] (diff) pr_merge.py:516-517. A branch cut from `origin/release-2`, with base `main`, pushes its commits to `release-2`. A stacked branch tracking `prev` does the same when the step sets `base: main`. Fix: `dst = branch`, or refuse a differing upstream.
3. [I] (diff) pr_merge.py:615. The hook payload has no `agent_id`, so a worker subagent can park a push question or use the parent's one-time yes. A direct subagent push cannot. Fix: send a non-empty `agent_id`, so an `ask` rule goes to the parent.
4. [I] (diff) pr_merge.py:519-524, 637-648. Only open PRs are listed. After a closed PR, `ready` silently opens a new one; after a squash merge it opens a duplicate. The old closed `PR:` line then makes every `status --wait` exit 3. Fix: check recorded `PR:` states first and refuse CLOSED or MERGED with the next step.
5. [I] (diff) pr_merge.py:585-587. A `bump` that fails halfway leaves edits, and the next run says "commit them first". Its new untracked files count as pre-existing, so a later bump commit omits them. Fix: name the changed and new files and say to revert or delete them.
6. [I] (diff) pr_merge.py:450-457. Output without `--wait` differs from base. With PR1 open and PR2 merged, base printed `pending 1` then `merged 2`; now the order is reversed. Fix: print `pending` inside the loop when `wait is None`.
7. [I] (diff) test_pr_flow.py. `ready` has no test for a closed PR or a failing `gh`. Add both with finding 4.
8. [M] (diff) pr_merge.py:563-566. A merge left open with a clean tree makes `git merge` fail, and `--abort` then discards that earlier merge. Fix: refuse when `MERGE_HEAD` exists.
9. [M] (diff) pr_merge.py:617. A hook `TimeoutExpired` escapes as a traceback. The 600 s merge timeout (466) skips the abort. Fix: convert to `Fail` and abort.
10. [M] (diff) pr_merge.py:770. A bad `AT_PR_POLL_SECONDS` (`0` or `abc`) now exits 2 for `merge`, `stack` and plain `status`. Fix: validate only when `--wait` is set.
11. [M] (diff) pr_merge.py:614-617 repeats the hook call at 721-724. Share one helper.

## Evidence
- Criterion 1 (`--wait` and `ready`, stubbed `gh`, ship list): partly, because of findings 1, 2 and 4. Code is at pr_merge.py:423-674; tests at test_pr_flow.py:104 and 185.
- Criterion 2 (push through the hook): partly. The hook runs at 614-619, and the three deny tests (218, 229, 260) use the real hook. Findings 1 and 2 get past it.
- Criterion 3 (defined and tested cases): partly. `status` covers them (123, 130, 136, 148), and partial rerun and dry run are tested (288, 304). `ready` closed and `gh` failure are not (findings 4, 7).
- Criterion 4 (unknown step or key): met, check.py:143-164, test 341. A repository without `ship` behaves as before.
- No force, rebase or PR merge path exists in `ready`. Detached HEAD is refused (503). No upstream gives `-u`. A conflict aborts cleanly.
- `--dry-run` does not fetch, push or write state. It runs `gh pr list` and `git status`, and does not check the push stamps.
- `bump` commits only what differs from HEAD plus new untracked files. No `shell=True`; `sh -c` runs only the configured command.
- `Merged:` is written once (417) in the format run-open.sh:37 and `parse_pending` read. The wait ends on timeout.
- phase-4/report.md is missing, so its exit-code table and Test plan were not checked. Exit codes were judged against the plan's Interfaces.
- Not run (read-only). For finding 1, in a scratch clone with `feat` tracking `origin/main`, run `git -c push.default=upstream push --dry-run -u origin feat`. Expect `feat -> main`. Also run `python3 scripts/tests/test_pr_flow.py` and `bash scripts/tests/test-at.sh`; expect both to pass.
- Consequences 1: `gh()` and `cmd_status` callers are compatible; `load_config` now also rejects a bad `ship` for `at check`.
- Consequences 2: git's `push.default` mapping was missed (finding 1).
- Consequences 3: new writes are the merge and bump commits, push, PR, `PR:` and `Merged:` lines, and a possible parked question (finding 3).
- Consequences 4: `cmd_stack` pins `refs/heads/`; `ready` does not.
- Consequences 5: push refusals print hook stderr cut to 700 characters; `bump` prints its last output line unredacted.
- Consequences 6: the upstream test misses findings 1 and 2.
