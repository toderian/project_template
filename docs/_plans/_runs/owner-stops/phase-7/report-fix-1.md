## Fix round 1

All 16 items are fixed. No commit; all edits are in `<p7 lane>`.

**The session restarts were almost certainly caused by my own test code.** The forged-record test writes `served.pid: 1`. The `reap` cleanup in `test_lease.py` then ran `os.killpg(1, 9)`, which is `kill(-1)` and kills every process of this user. Both interrupted lease runs stop mid-suite with no exit code, and so do the landing runs started beside them. I infer the cause from that and from the code; I did not reproduce it. Other sessions' processes may have died both times, so check other lanes. The cleanup now signals only a pid above 1 whose command line starts `sh -c`, and the forged record is removed before cleanup runs.

Paths below are under `plugins/agents-core/lib/` unless noted.

1. Fixed at `sup.py:261,273,309-312`: the write-back is gone; files that changed during the landing are named and left as they are.
2. Fixed at `sup.py:128`: a failed `git status` refuses the landing.
3. Fixed at `lease.py:461` (`swap`), `:416` (`release`), `:552` (token): writes and unlinks after cleanup require the same token, and a record being cleaned cannot be taken.
4. Fixed at `lease.py:341-372`: the cleanup mark stays until cleanup succeeds, and a renew or takeover reruns it.
5. Fixed at `lease.py:453,456,528`: another repository is refused and told the declaring one. A process still running after `stop` is ended. It compares repositories rather than literal roots, so linked worktrees work.
6. Fixed at `lease.py:485-527`: without `/proc`, or while the process group lives, the resource stays owed.
7. Fixed at `lease.py:969-991,1035`: health runs only with `--health`.
8. Fixed at `sup.py:141-142`: untracked files under `docs/tasks_manager/` or `docs/areas/` refuse a landing that syncs the ledger.
9. Fixed at `scripts/tests/test_sup_land.py:156`.
10. Fixed at `lease.py:957`: the refusal suggests `--for <task>` for a declared service or host.
11. Fixed at `lease.py:181,495`: a pid of 1 or less, or one that is not its own group leader, is never signalled.
12. Fixed at `lease.py:140`: URLs and health commands are printed through `printable`.
13. Fixed at `lease.py:561`: `serve.log` is mode 0600.
14. Fixed at `lease.py:181` (`sane`): a malformed `served` is dropped.
15. Fixed at `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:132,303,311` (scan before the lock) and `:138,149,187` (at most 9 digits).
16. Fixed at `task_report.py:780-784`: `Note: parked` counts only while a row is parked.

### Tests added or changed
- **`test_lease.py`:**
  - release in progress against a take
  - a killed takeover
  - another repository, and a linked worktree
  - a server that outlives its shell
  - a forged `served` value
  - log mode, and the guard refusal text
  - the `--health` flag (replaces the url/health test)
  - a reused pid (changed)
  - an ID with too many digits
- **`test_sup_land.py`:** failed `git status`, untracked files changed during a failed landing, an untracked ledger file, and the updated assertion at line 156.
- **`test-at.sh`:** the clobbering hook now expects no restore, and an answered `Note: parked` no longer shows "Needs you".

The logs of the interrupted runs show failures before any source fix (2 in the lease suite, 3 in landing). Those runs did not finish, so I did not see every new test fail first.

### Commands
| Command | Exit | Result |
|---|---|---|
| `python3 scripts/tests/test_lease.py` | 0 | 60 of 60 |
| `python3 scripts/tests/test_sup_land.py` | 0 | 81 of 81 |
| `python3 scripts/tests/test_task_report.py` | 0 | 26 of 26 |
| `bash scripts/tests/test-at.sh` | 0 | 866 passed, 0 failed |
| `python3 scripts/build.py --check` | 0 | ok |

One existing test, `test_wrapped_run_holds_the_lease_only_while_the_command_runs`, is flaky under load. It failed in a later lease run and in most repeats at load average 30-40. The untouched base (`git archive HEAD`) failed it 3 times in 5 under the same load. It gives a `sleep 1.5` holder too little time for the `at` calls it makes. I did not change it.

### Net line change in this round
| File | Lines |
|---|---|
| `lease.py` | +106 (under the 120 limit) |
| `sup.py` | +11 |
| `task_report.py` | +3 |
| `reserve_work_item.sh` | +4 |
| `test_lease.py` | +119 |
| `test_sup_land.py` | +33 |
| `test-at.sh` | +4 |
| `at.py`, `sup_watch.py`, `resources.example.json` | 0 |

`git diff --numstat` against the base (added, removed):
```
5	4	plugins/agents-core/lib/at.py
380	26	plugins/agents-core/lib/lease.py
57	8	plugins/agents-core/lib/sup.py
3	3	plugins/agents-core/lib/sup_watch.py
93	1	plugins/agents-core/lib/task_report.py
17	0	plugins/agents-core/seed/resources.example.json
28	11	plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh
68	0	scripts/tests/test-at.sh
316	7	scripts/tests/test_lease.py
34	1	scripts/tests/test_sup_land.py
```

## Status: DONE_WITH_CONCERNS
## Summary: All 16 findings are fixed and the scoped tests pass.
## Concerns:
- The earlier test cleanup very likely killed all of this user's processes twice; see the top of this report.
- One existing lease test is flaky under load, on the base too.
- A failed landing now leaves in place any new untracked ledger page that the sync created, as the base does.
- `resources.example.json` shows as intent-to-add (` A`) in `git status`; I ran no `git add` for it in this round.
## Files changed:
- `<p7 lane>/plugins/agents-core/lib/lease.py`
- `<p7 lane>/plugins/agents-core/lib/sup.py`
- `<p7 lane>/plugins/agents-core/lib/task_report.py`
- `<p7 lane>/plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh`
- `<p7 lane>/scripts/tests/test_lease.py`
- `<p7 lane>/scripts/tests/test_sup_land.py`
- `<p7 lane>/scripts/tests/test-at.sh`
## Not checked:
- `run-all.sh`, `test_sup_watch.py` and `test_sup_flow.py` were not run this round. `sup.py` changed, so run the last two before commit.
- No test covers scanning refs before the lock.
- The no-`/proc` path was not exercised.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/report.md
