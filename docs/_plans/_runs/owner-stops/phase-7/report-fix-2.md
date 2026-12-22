## Fix round 2

All 9 items are fixed and every scoped check passes. No commit. Items 1 to 5 were in before any test ran.

1. `scripts/tests/test_lease.py:538`: the pid goes through `kill_group`, the `take` before it is asserted, and the test waits for the process to be gone.
2. `scripts/tests/test_lease.py`: the `pkill` cleanup is deleted.
3. `scripts/tests/test_lease.py:8` (`kill_group`), `:473` (`reap`): the helper checks int type, pid above 1, group leader, not the runner's own group, and the full `sh -c` command line.
4. `plugins/agents-core/lib/lease.py:513`: type, pid, own-group and `sh -c` checks now sit directly before the signal loop.
5. `plugins/agents-core/lib/lease.py:81`: a pid of 0 or less does not read as alive.
6. `plugins/agents-core/lib/sup.py:123,152` (`ledger_reads`): only what the ledger sync reads is refused, compared by path segments, and `_runs/` is left alone. Besides the three you listed, it covers `_inbox_archived/`, `_areas.md` and `_roadmap.md`, which the sync also reads.
7. `plugins/agents-core/lib/lease.py:302,312`: `run_restore` uses `swap`. Plain records had no token, so they now get one (`:348`), and a renew keeps it.
8. `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:139,150`: a scanned number has at most 8 digits.
9. `plugins/agents-core/lib/lease.py:995`: `what` is printed through `printable`.

### Kill sites left (`grep -nE "kill_group|killpg|pkill|os\.kill|kill "`)

| Site | Pid source | Signal |
|---|---|---|
| `test_lease.py:16` | argument of `kill_group`, after all its checks | 9 |
| `test_lease.py:473` | record file, through `kill_group` | 9 |
| `test_lease.py:538` | record file, through `kill_group` | 9 |
| `test_lease.py:632` | the test's own `Popen` object | 9 |
| `test_lease.py:659` | the test's own `Popen` object | 9 |
| `lease.py:84` | record file, required above 0 | 0 (probe only) |
| `lease.py:486` (`group_alive`) | `served.pid` from a record, above 1 (`sane`, `end_served`) | 0 (probe only) |
| `lease.py:518` | `served.pid` from a record, after the checks at `:513` and the start-time, command and leader checks | TERM, KILL |
| `lease.py:539` | message text, not a signal | none |

`test_lease.py:8` is the helper's definition. The other `.kill()` calls in the test file are methods on its own `Popen` objects.

### Tests added or changed
- **`test_lease.py`:**
  - a recorded command that is not a `serve` shell is never signalled
  - a recorded pid of 0 or -1 does not read as a live holder
  - a late restore failure does not overwrite a newer plain hold
  - `AUTH-999999999` added to the oversized-ID test
  - an escape character in `what` added to the health-flag test
- **`test_sup_land.py`:** an untracked `docs/areas` symlink refuses, and `_runs/x/notes.md` is left alone.

### Commands
| Command | Exit | Result |
|---|---|---|
| `python3 scripts/tests/test_lease.py` | 0 | 63 of 63 |
| `python3 scripts/tests/test_sup_land.py` | 0 | 81 of 81 |
| `python3 scripts/tests/test_sup_watch.py` | 0 | 59 of 59 |
| `python3 scripts/tests/test_sup_flow.py` | 0 | 8 of 8 |
| `bash scripts/tests/test-at.sh` | 0 | 866 passed, 0 failed |
| `python3 scripts/build.py --check` | 0 | ok |

The flaky lease test passed this time.

### Net line change in this round
| File | Lines |
|---|---|
| `lease.py` | +3 |
| `sup.py` | +10 |
| `reserve_work_item.sh` | +1 |
| `test_lease.py` | +42 |
| `test_sup_land.py` | +8 |
| all other files | 0 |

`git diff --stat` covers the same 10 files as in round 1, and this round adds no file.

## Status: DONE_WITH_CONCERNS
## Summary: All 9 round-2 findings are fixed and the scoped checks pass.
## Concerns:
- From round 1: my earlier test cleanup very likely killed all of this user's processes twice. This is inferred, not reproduced, so check other lanes if you have not.
- `resources.example.json` still shows as intent-to-add (` A`) in `git status`.
## Files changed:
- `<p7 lane>/plugins/agents-core/lib/lease.py`
- `<p7 lane>/plugins/agents-core/lib/sup.py`
- `<p7 lane>/plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh`
- `<p7 lane>/scripts/tests/test_lease.py`
- `<p7 lane>/scripts/tests/test_sup_land.py`
## Not checked:
- I did not run the new tests against the code before the fix, so I have not seen them fail.
- `run-all.sh` was not run.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/report.md
