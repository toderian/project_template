## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)

Paths are under `<p7 lane>/`.

**Task 1** (`lease.py` = `plugins/agents-core/lib/lease.py`; `test_lease.py` = `scripts/tests/test_lease.py`)
1. fixed: `test_lease.py:536-539`
2. fixed: `pkill` gone, `test_lease.py:693-700`
3. fixed: `test_lease.py:8-18`, `:469-473`
4. fixed: `lease.py:513-516`
5. fixed: `lease.py:81`
6. fixed: `plugins/agents-core/lib/sup.py:123-130,152`; test `scripts/tests/test_sup_land.py:256-265`
7. fixed: `lease.py:302,312,348,371,395`
8. fixed: `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:139,150`
9. fixed: `lease.py:995`

**Task 2: kill sites**

| Site | Pid source | Signal |
|---|---|---|
| `test_lease.py:16` | `kill_group`, after all checks | 9 |
| `test_lease.py:473,538` | record file, via `kill_group` | 9 |
| `test_lease.py:35,72,144,270,298,367,371,394,424,541,583,706` | own `Popen` `.kill()` | 9 |
| `test_lease.py:438` | own `Popen` `.terminate()` | TERM |
| `test_lease.py:632,659` | own `Popen.pid`, `killpg` | 9 |
| `lease.py:84` | record, `> 0` | 0 only |
| `lease.py:486` | served pid, `> 1` via `sane` | 0 only |
| `lease.py:518` | record, checked at `:498-516` | TERM, KILL |
| `lease.py:656` | own `Popen` `send_signal` | forwarded |

No unguarded site is left. 1, 0, -1 or a non-integer cannot reach a non-zero signal by any path in these two files. No `pkill` or shell `kill` remains.

**Task 3**
- No new critical regression or unmet P7 criterion found.
- `ledger_reads`: another session's `_runs/` file no longer refuses. Untracked `_todos/` files, area pages and a `docs/areas` symlink do refuse.
- The area-page case rests on code (`sup.py:127`); no test creates an untracked page.

## Evidence
I ran no tests. Pass counts come from the implementer's report, which also says the new tests were not run against the pre-fix code.
