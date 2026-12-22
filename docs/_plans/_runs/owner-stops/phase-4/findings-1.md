# P4 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL), `review-security.md` (security auditor, FAIL for P4),
`../architecture-review-peer-2.md` (peer, blocking edit 2). Merged by site. Paths are under
`plugins/agents-core/lib/` unless a directory is given. Fix every item in one round; run only the scoped tests.

## Blocking

1. `pr_merge.py:516-517, 541-544, 620` — the push has no destination, so git picks one from `push.default`,
   `branch.<name>.merge` or `remote.origin.push`. With `feat` tracking `origin/main` and `push.default=upstream`,
   `git push -u origin feat` updates `main` while the hook checked `feat`. Fix: the destination is always the
   current branch name, never the upstream; push `<branch>:refs/heads/<branch>`; refuse unless
   `plain_branch(dst, repo)` (a tag ref or a name with shell text is refused); print the owner's command with
   `shlex.join`. Tests: `push.default=upstream` with an upstream on the base (remote `main` must not move); a
   branch cut from `origin/release-2` with base `main`; `branch.feat.merge refs/tags/v9.9.9` is refused.
2. `pr_merge.py:615` — the hook payload has no `agent_id`, so a worker's push is treated as the parent session's
   and can park a question or consume the owner's one-time yes. Fix: send a fixed non-empty `agent_id`
   (`at-pr-ready`), so an `ask` rule refuses without parking. Test it.
3. `pr_merge.py:519-524, 637-648` — only open PRs are listed. After a closed PR `ready` opens a new one; after a
   squash merge it opens a duplicate; the stale `PR:` line then makes every `status --wait` exit 3. Fix: read the
   recorded `PR:` states first and refuse CLOSED or MERGED with the next step. Tests: closed PR, merged PR, a
   failing `gh`.
4. Retry after a bump (peer). A step already done is skipped on a rerun: a `bump` is done when its commit is on
   the branch and not yet on the remote. Test: the bump succeeds, the push is refused, the second run does not
   bump again and pushes the same commit.

## Important

5. `pr_merge.py:585-587` — a `bump` that fails halfway leaves edits and the next run says "commit them first";
   its new untracked files later count as pre-existing. Fix: name the changed and the new files and say to revert
   or delete them.
6. `pr_merge.py:450-457` — output without `--wait` changed order against the base (`pending` before `merged`).
   Restore the old order when `wait is None`.
7. `pr_merge.py:617` — the gate inherits the caller's environment: `BASH_ENV=/tmp/e at pr ready` makes every gate
   pass. Fix: run the hook with `BASH_ENV` and `ENV` removed. Share one helper with the call at 721-724.

## Minor

8. `pr_merge.py:563-566` — refuse when `MERGE_HEAD` exists, before merging the base.
9. `pr_merge.py:617, 466` — a hook `TimeoutExpired` escapes as a traceback; the 600 s merge timeout skips the
   abort. Convert both to `Fail`, and abort the merge.
10. `pr_merge.py:770` — validate `AT_PR_POLL_SECONDS` only when `--wait` is set. Cap `--wait` at a `WAIT_MAX`
    constant and give `--interval` a minimum.
11. `pr_merge.py:592` — the bump commit refuses paths under `.creds/` and `.venv/`.
12. `pr_merge.py:418` — write `oid` only when it is a hex sha and `mergedAt` only when it is an ISO time.

## Not in this round

- `hooks/block-dangerous-git.sh:379, 419` (pre-existing): a typed `git push origin feat` has the same mapping
  hole, and git accepts abbreviated options (`--mirr`). Filed as a follow-up; the file is P1's.
