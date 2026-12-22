## Status: DONE_WITH_CONCERNS

## Summary
Service holds, `at task status --all`, the narrower landing check and the cross-ref ID scan with its refusal are in the lane worktree, uncommitted.

**Incident:** a patch script failed, its `cd` was skipped, and my test additions went into the live checkout's `scripts/tests/test_lease.py`. That file also ran there once, with temporary state. The diff was 184 added lines, all mine. I copied it to the lane and rewrote the live file from `HEAD`; `git status` there matches the starting state.

## Test plan
| Behaviour | Layer and tests |
|---|---|
| hold, refusal, takeover, stop, kill guard, release | CLI, `Service` in `test_lease.py`; fixtures under 100 lines |
| seed example parses | same |
| reserve across refs, unwritable refusal | script, `Reserve` |
| landing, `status --all` | CLI, `test-at.sh` |

## Criteria (files under `plugins/agents-core/lib/`)
1. **Leases:** `lease.py` `take` (:313), `stale` (:269), `cleanup`/`end_served`, `hold_record`.
   - `take <res> --for ID [--serve]` makes the hold; `release` ends it. `resources` adds URL and health; `list` adds age and URL.
   - Takeover keeps overdue-and-idle and owed, adds "task archived or closed", and never takes `bound`.
   - `stop` runs before the new `serve`.
2. **Status:** `task_report.py` `status_all`, `at.py:1790`.
3. **Landing:** `sup.py` `landing_leaves` (:123), `squash_and_commit`.
   - Staged or modified tracked files and dirty worker checkouts still refuse.
   - `test-at.sh` covers untracked survival on success and failure, the untracked ledger page and the dirty worker.
4. **IDs:** `reserve_work_item.sh` `ref_names`; `init_state` now refuses when the state directory is unwritable.
5. **Doctor warning:** dropped.

**Review corrections:** all applied; later ones win. No `at lab`, `claim` or `status` subcommand, no `at status`, no doctor change. The earlier "keep the sandbox fallback" is replaced by the refusal.

**Schema** (`.agents/resources.json`): `kind` (`service`|`host`), `what`, `match` (optional for these kinds), `port`, `serve`, `stop`, `health`, `url`, `restore`, `max_hours` (24), `idle_minutes`, `restore_timeout_minutes`.

**Record:** `service`, `session`, `pid`, `pid_start`, `task`, `reason`, `start`, `claimed`, `ttl`, `checkout`, `repo`, `url`, `restore`, `served{pid,start,argv}`, `took_from`, `owed`.

## Checks
- `test_lease.py`: exit 0, 51 OK. It holds the reservation tests.
- `test-at.sh`: exit 0, 864 passed, 0 failed. The first run also failed `at notify with nothing configured exits 0`; it did not recur.
- `test_sup_watch` 59, `test_sup_flow` 8, `test_task_report` 26: OK.
- `test_sup_land`: exit 1, 77 of 78 pass.
- `build.py --check`: ok.

`git diff --stat`: 8 files, +697/-54, plus `seed/resources.example.json`. `task_report.py` was added to the fence by the coordinator.

## Changes needed outside the fence
- `scripts/tests/test_sup_land.py:156`: the old assertion expects an untracked file to refuse. Use `write(...); g(self.hub, "add", "dirty.txt"); self.refused(...)`, then `g(self.hub, "rm", "-qf", "dirty.txt")`. The test passes with this edit (run in memory).
- `hooks/run-guard.sh`, `write_status`, after `echo "text=${text}"`: add `echo "needs=${ASK:-}"`. Without it, `--all` misses a `Needs you:` given with `WAITING`.

## CHANGELOG draft
- `at lease take --for ID [--serve]` holds a declared service or host for a task; a closed task's hold can be taken over after its server is stopped.
- `at task status --all` lists every armed run on the machine.
- `at sup land` leaves unrelated untracked files alone.
- `at reserve` skips IDs used on other branches and refuses when its state directory is unwritable.

## Guesses
- A service hold requires `--for`; its TTL defaults to `max_hours`.
- Without `CLAUDE_PID`, session death is not detected.
- A dead session follows the old rule: free, or owed when something needs stopping.
- `release` stops only a `--serve` server; takeover always runs a declared `stop`.
- Only a `take` from a checkout declaring the service can take its hold over.

## Concerns
- The live-checkout slip above.
- Sandboxes without a writable state directory can no longer reserve IDs.
- Resource names are host-wide, so two repositories declaring `preview` share one lease.
- An untracked empty inbox placeholder may still fail the ledger check during a landing (not tested).

## Blocking on
Nothing.

## Files changed
In `<p7 lane>/`:
- `plugins/agents-core/lib/`: `lease.py`, `at.py`, `sup.py`, `sup_watch.py`, `task_report.py`
- `plugins/agents-core/seed/resources.example.json`
- `plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh`
- `scripts/tests/`: `test-at.sh`, `test_lease.py`

## Not checked
- `run-all.sh`.
- URL health checks against a real server.
- Behaviour without `/proc`: a served process is never killed there.
- A landing with a real ledger sync beside untracked ledger files.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/report.md
