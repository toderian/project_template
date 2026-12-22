# P7 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL), `review-security.md` (security auditor, FAIL). Merged by site. Paths are
under `plugins/agents-core/lib/` unless a directory is given. Fix every item in one round; run only the scoped
tests.

## Blocking

1. `sup.py:259, 282, 299-302` — a failed landing writes its pre-merge snapshot back over untracked files. When
   another session edited or deleted such a file while the landing ran (a slow pre-commit hook, the ledger sync),
   the snapshot overwrites the newer edit or recreates the file, and `write_bytes` follows an untracked symlink
   out of the repository. Fix: remove the write-back. `reset --hard` leaves untracked files alone and overlapping
   paths are already refused. Report the files that changed during the landing; restore only what the ledger sync
   itself wrote, never through a symlink. Change the clobbering-hook test, which asserts the restore.
2. `sup.py:127` — `landing_leaves` ignores the exit code of `git status`; a failed status reads as clean and a
   later `reset --hard` can discard tracked edits. Use `git_out` (refuse on a nonzero code). Test it.

## Important

3. `lease.py:396-399, 360, 442, 467, 474` — `release` races with takeover: A's task closes, A releases with a slow
   `stop` or `restore`, B takes over, A then unlinks B's record or replaces it with "owed". Fix: one unique token
   per record, compared under the lock before every write or unlink; a record is marked `releasing` during
   cleanup and is not taken over meanwhile. Test the interleaving.
4. `lease.py:340-341, 349-364` — the taker is killed during a slow `stop` and retries: the retry is a renew that
   returns 0, `stop` and `restore` never rerun, the old server keeps serving. Fix: a pending-cleanup mark that
   stays until the cleanup succeeded; a renew reruns it. Test it.
5. `lease.py:434-437, 358` — resource names are host-wide but cleanup runs the commands of the caller's
   repository: repository B takes over repository A's `preview` and runs B's `stop`; A's process is never
   signalled and its record is dropped. Also a `stop` that exits 0 without ending the server drops `served`.
   Fix: record the declaring root; takeover and `release` from another root are refused with a message naming
   it; after `stop`, call `end_served` when the recorded process still runs. Test both.
6. `lease.py:413` — `end_served` returns success when it cannot prove the server stopped (no `/proc`; the
   `serve` shell exited while its children run). Fix: return failure (the resource is owed) without `/proc` or
   while the process group still exists.
7. `lease.py:877` — `at lease resources` now runs `health` through `sh -c`, so a listing executes a command a
   pull request can add. Fix: probe only with an explicit `--health`; the plain listing prints the declared
   values. Test that the plain listing runs nothing.
8. `sup.py:281-287` — another session's filled, uncommitted task file under `_todos/` is read by the ledger
   sync, and `add -u` commits its ledger rows while the file stays out. Fix: untracked files under
   `docs/tasks_manager/` and `docs/areas/` count as overlap when a ledger sync runs (the landing refuses and
   names them). Test it.
9. `scripts/tests/test_sup_land.py:156` — now inside your fence: update the assertion to the new rule as you
   proposed (an added file still refuses), and run `python3 scripts/tests/test_sup_land.py`.

## Minor

10. `lease.py:855-856` — the guard refusal suggests `at lease take X --ttl N` without `--for`; add `--for`.
11. `lease.py:418` — require `pid > 1` and `getpgid(pid) == pid` before a signal; a forged record with pid 1
    turns `killpg` into `kill(-1)`.
12. `lease.py:147` — print `url` through `printable`.
13. `lease.py:462` — create `serve.log` with mode 0600.
14. `lease.py:104` — validate `served` in `read`; a malformed value must not break `at lease list`.
15. `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:121-127, 148` — scan the refs before
    taking the lock (waiters give up after 10 s), and cap the digits of a scanned ID so a huge number in a
    branch cannot overflow the counter or stick in the high-water mark.
16. `task_report.py:780-783` — an answered `Note: parked` stays "Needs you" while any row is open; require a
    parked row.

## Not in this round

- `hooks/coordinator-tools.sh:92`: the coordinator fence for `at lease take --serve` and
  `at lease resources --health` is another lane's file.
- Residual: any same-user session can forge closure by creating an uncommitted archived task file in the
  holder's checkout; `status --all` shows other repositories' question text.
