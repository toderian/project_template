## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: PASS with gaps. All four P7 boxes are implemented, but the live-holder and failed-restore protections have holes (findings 2-4).
Quality: FAIL. One critical data-loss path.
## Findings: 9 (C:1 I:5 M:3)
1. [C] (diff) plugins/agents-core/lib/sup.py:299-302. Input: another session edits or deletes its untracked file while the landing runs, then the hook, sync or commit fails. Effect: the old snapshot (line 259) overwrites the newer edit or resurrects the file, writing through symlinks. Fix: never write these files back (`reset --hard` leaves them), only report changes; adjust the clobbering-hook test.
2. [I] (diff) plugins/agents-core/lib/lease.py:396-399. Input: A closes its task and runs `release`; B takes over while A's `stop`/`restore` runs. Effect: A unlinks B's record, B's server is orphaned and the resource shows free. Fix: under the lock, unlink only if the record is unchanged, and block takeover while releasing.
3. [I] (diff) lease.py:340-341,349-364. Input: the taker is killed during a slow `stop` (tool timeout; limit is 10 min) and retries. Effect: the retry is a "renew" returning 0; `stop`/`restore` never rerun and the old server keeps serving. Fix: keep a pending-cleanup mark until cleanup succeeds, and rerun it on renew.
4. [I] (diff) lease.py:434-437,358. Input: `stop` exits 0 without ending the server, or repo B (same name `preview`) takes repo A's hold and runs B's `stop`. Effect: `served` is dropped while the process lives; in the second case A's `restore` never runs. Fix: after `stop`, call `end_served` if `served_running`; record the declaring root and run its commands.
5. [I] (diff) sup.py:127. Input: `git status` fails (for example a broken submodule). Effect: empty output reads as clean, and a later `reset --hard` can destroy tracked edits; the old `git_out` refused. Fix: refuse on a nonzero return code.
6. [I] (diff) sup.py:281-287. Input: another session's filled, uncommitted task file in `_todos/`. Effect: `sync_todo_ledgers.py:1248` reads it, `add -u` commits its ledger rows, and the file itself stays out. Fix: treat untracked files under `docs/tasks_manager/` and `docs/areas/` as overlap when a ledger sync runs.
7. [M] (diff) lease.py:855-856. The guard refusal suggests `at lease take X --ttl N` without `--for`; for a service or host with `match` this exits 2. Add `--for`.
8. [M] (diff) reserve_work_item.sh:121-127. One `ls-tree` per ref tip runs under a lock that waiters abandon after 10 s. With thousands of refs, concurrent reservations fail. Scan before locking.
9. [M] (diff) task_report.py:780-783. An answered `Note: parked` stays "Needs you" while any row is open. Require a parked row.

## Evidence
- Service leases: `bound` is refused (lease.py:271), and pid, start time and argv are checked before a kill (104, 413). `flock` serializes two takes. `stop` precedes `serve`, and a failed or timed-out `stop` leaves the resource owed.
- A live holder's server can be stopped once overdue and idle. Without `match`, that means right after `max_hours`; this is the documented rule.
- Existing resources files without the new keys keep their behavior. A missing `--ttl` still exits 2.
- `status --all`: works across repositories and tolerates a bad `state.md`; DONE runs are skipped.
- Landing: staged, modified and dirty-worker cases refuse and are tested. Findings 1, 5 and 6 are the gaps.
- IDs: local and remote-tracking refs are scanned. The unwritable-state refusal names the path and allocates nothing. Both are tested.
- Tests: none covers findings 1-6 or concurrent `take`. I ran no tests.
- Consequences 1: `sup_ask` `take`/`release` and `sup.py` `_with_lease` remain compatible.
- Consequences 2: the ledger sync reads untracked files (finding 6).
- Consequences 3: new writes are the serve log and hold records; `resources` now executes `health`.
- Consequences 4: `release` versus takeover (finding 2).
- Consequences 5: failed cleanup prints the command and marks the resource owed.
- Consequences 6: the clobbering-hook test asserts the restore that causes finding 1.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/review.md
