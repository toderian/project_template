## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 6 (C:0 I:3 M:3)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/re-review-1.md

1. [I] (diff) sup.py:141-142. Input: a ledger repo with another session's untracked `docs/tasks_manager/_runs/x/notes.md`. Effect: landing refuses, although the landing does not change that path (P7 criterion 3 unmet). Fix: refuse only files the ledger sync reads, such as `_todos*/` and area pages, not `_runs/`.
2. [I] (diff) test_lease.py:531. A raw record pid reaches `killpg` unchecked, and the earlier `take` result is not asserted. A product regression writing 1 kills all user processes; 0 kills the test's group. Fix: `kill_group`.
3. [I] (diff) test_lease.py:689. A raw record pid reaches `pkill -9 -g`. A value of 0 kills the runner's own group. Fix: delete this cleanup; `sleep 30` expires by itself, and a leaderless group cannot be verified.
4. [M] (diff) test_lease.py:461-464. The guard lacks leader, full-argv and start-time checks, so a reused pid running another `sh -c` group can be killed. Fix: `kill_group`.
5. [M] (diff) lease.py:515. Type and command checks are not beside the signal; "expected" argv comes from the same file. Fix, in `end_served` before the loop: require `type(pid) is int and pid > 1 and pid != os.getpgrp() and served["argv"][:2] == ["sh", "-c"]`, plus the existing start, argv and leader checks.
6. [M] (pre-existing) lease.py:84. A file pid of 0 or -1 reaches `os.kill(pid, 0)`. Nothing is killed, but the record reads as alive. Fix: require `pid > 0`.

Test helper: `kill_group(pid, argv)` returns without signalling unless `type(pid) is int`, `pid > 1`, `os.getpgid(pid) == pid != os.getpgrp()`, and `/proc/<pid>/cmdline` equals `argv`, which starts `sh -c`.

## Task 1
All under `plugins/agents-core/lib/` unless noted. 1-16 are **fixed**:

1 sup.py:273,308-314. 2 sup.py:127-129. 3 lease.py:435-439,461-474. 4 lease.py:341-344,366-394. 5 lease.py:453-458,534-536. 6 lease.py:495-525. 7 lease.py:969 onward,1045. 8 sup.py:141-142 (too broad, finding 1). 9 scripts/tests/test_sup_land.py:156-161. 10 lease.py:957. 11 lease.py:184,499,507. 12 lease.py:152 and listing. 13 lease.py:561-562. 14 lease.py:181-189,204,606. 15 reserve_work_item.sh:132,138,149,187,303,311. 16 task_report.py:780-784.

## Kill sites
| Site | Pid source | Can 1/0/-1/non-int reach? |
|---|---|---|
| lease.py:84 `kill 0` | file | 1/0/-1 yes, signal 0 only |
| lease.py:487 `killpg 0` | file, via `sane`/499 | no |
| lease.py:515 `killpg` | file | no today (finding 5) |
| lease.py:308,480,595 timeout kill | own child | no |
| lease.py:653 `send_signal` | Popen | no |
| test_lease.py:22,59,131,257,285,354,358,381,411,533,575 `.kill`; 425 `.terminate` | Popen | no |
| test_lease.py:464 | file | no (finding 4) |
| test_lease.py:531 | file | **yes** |
| test_lease.py:624,651 `killpg` | own Popen, unreaped, new session | no |
| test_lease.py:689 `pkill` | file | **yes** |
| test-at.sh:3201 `kill` | `$!` | no |
| test-at.sh:812-813 `kill -0` (outside fix diff) | file | possible, signal 0 only |

sup.py and test_sup_land.py have none.

## Evidence
- Token: post-cleanup service writes use `swap`. `run_restore` (lease.py:312) writes without a token, but only for plain leases.
- Pending mark, renew rerun, linked worktrees and no untracked write-back: no critical regression found by reading. No tests run.
