# P7 fix round 2: merged findings (last round)

Sources: `re-review-1.md` (reviewer, FAIL), `re-review-1-security.md` (security auditor, PASS with follow-ups).
Paths are under `plugins/agents-core/lib/` unless a directory is given. Round 1 items 1 to 16 are fixed; these
are what remains. Run only the scoped tests.

## Signalling (do these first)

1. `scripts/tests/test_lease.py:531` — a pid read from a record reaches `os.killpg` unchecked, and the `take`
   before it is not asserted. A product regression that writes 1 kills every process of the user; 0 kills the
   test's own group.
2. `scripts/tests/test_lease.py:689` — a pid read from a record reaches `pkill -9 -g`; 0 kills the runner's own
   group. Delete this cleanup: `sleep 30` ends by itself and a leaderless group cannot be verified.
3. `scripts/tests/test_lease.py:461-464` — the `reap` guard lacks the leader and full-argv checks.

   One helper for 1 and 3, used at every place the test file signals a pid that did not come from its own
   `Popen` object: `kill_group(pid, argv)` returns without signalling unless `type(pid) is int`, `pid > 1`,
   `os.getpgid(pid) == pid`, `pid != os.getpgrp()`, and `/proc/<pid>/cmdline` equals `argv`, which starts
   `sh -c`. No other call of `os.kill`, `os.killpg`, `pkill` or `kill` on a file-read pid may remain in the
   file; say so in your report with a `grep -n` of the kill sites.
4. `lease.py:515` — the type and command checks are not beside the signal. In `end_served`, directly before the
   signalling loop, require `type(pid) is int and pid > 1 and pid != os.getpgrp()` and
   `served["argv"][:2] == ["sh", "-c"]`, in addition to the existing start-time, argv and leader checks.
5. `lease.py:84` — a file pid of 0 or -1 reaches `os.kill(pid, 0)` and the record reads as alive. Require
   `pid > 0`.

## Landing

6. `sup.py:141-142` — the overlap rule is too broad: another session's untracked
   `docs/tasks_manager/_runs/x/notes.md` refuses a landing that does not change it. Refuse only what the ledger
   sync reads: task files under `_todos*/` and `_inbox/`, and area pages; not `_runs/`. Compare path segments, so
   an untracked symlink named exactly `docs/areas` or `docs/tasks_manager` is also refused. Test both.

## Small

7. `lease.py:313` — `run_restore` writes "owed" without the token check; a late failure can overwrite a newer
   plain hold. Use `swap`.
8. `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:187` — `AUTH-999999999` on a branch
   yields a 10-digit ID whose high-water mark is then ignored. Ignore a scanned number that would leave no room
   (cap the scanned value one digit lower than the counter's limit, or refuse with a message).
9. `lease.py:992` — print `what` through `printable`.

## Not in this round

- `sup.py:299-310` (adjacent): a failed landing's `reset --hard` discards tracked edits made meanwhile. Filed as
  a follow-up; the landing already refuses a dirty tracked tree at its start.
- `scripts/tests/test-at.sh:812-813` (outside the diff): `kill -0` on a file pid, signal 0 only.
- The existing test `test_wrapped_run_holds_the_lease_only_while_the_command_runs` is flaky under load on the
  base too; leave it.
