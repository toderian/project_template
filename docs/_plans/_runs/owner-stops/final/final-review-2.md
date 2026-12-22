## Status: DONE
## Verdict: PASS
## Findings: 7 (C:0 I:2 M:5)

1. [I] (diff) `plugins/agents-core/hooks/lib/run-open.sh:38,52`
   - **Trigger:** all rows are committed and closeout wrote `Awaiting merge: <url>`, but `at pr merge` never ran for that code PR, for example after `at pr ready`, which writes only `PR:`.
   - **Effect:** the run ends DONE and the notice lists the merge. `sup_workers.pending_merges` (`lib/sup_workers.py:467`) and plain `at pr status` read only `Merge pending:`. They report no waiting merge, so a dependent task gets no `at pr stack` hint.
   - **Fix:** have `pr_merge.Run.pending` and `parse_pending` count these URLs too, or require `Merge pending:` before DONE.

2. [I] (diff) `plugins/agents-core/lib/peer.py:375`, `hooks/run-guard.sh:690`
   - **Trigger:** the push gate is spent with the merge base unmoved, at level `strict`, or on an old-format gate row with no `base`.
   - **Effect:** no auto gate can open, yet `limit=1, used=0`, so no `Note: review cap reached:` is written. `owner-only: review cap` is refused. The send-back says "Open it", but `at peer run` refuses.
   - **Fix:** write the note whenever `push_reservation` raises the spent-gate `GateError`.

3. [M] (diff) `lib/task_run.py:1173`: a repo or task with `Autonomy max` L1 gets `autonomy: L3` in the driver-written state, so a resuming coordinator reads the wrong level. Fix: resolve the registry and task cap.

4. [M] (diff) `lib/lease.py:589-596`: a `health` URL that answers non-HTTP raises `http.client.BadStatusLine`, which is not an `OSError`. `at lease resources --health` then tracebacks. Fix: also catch `http.client.HTTPException`.

5. [M] (diff) `lib/peer.py:326`: `_note_cap` rewrites `state.md` without the flock that `run-state set` holds. A concurrent set can be lost. Fix: append under that flock.

6. [M] (diff) `lib/at.py:2455`: `grant check owner-only` lost its only hook caller. It still accepts `review cap` and `new gate` ungated, unlike `armed_owner_match`. Fix: delete it.

7. [M] (adjacent) `maintenance_handoff.py:120`: the `action` regex accepts only a bare `owner: deploy|publish`. The new `deploy: <item> | reply:` form sets no `action`. Fix: allow that suffix.

## Writer and reader table

| Line form | Writers | Readers | Result |
|---|---|---|---|
| `Run: BLOCKED owner-only:` | agent, `sup_watch` note, `run_watch` prompt | run-guard, `run_watch`, `sup_event`, `maintenance_*` | OK except 7 |
| `Run: WAITING` | agent | run-guard, `run_watch` | OK |
| `Note: review cap reached:` | `peer._note_cap` only | run-guard, `sup_ask` | prefixes match; 2 |
| `Awaiting merge:` | closeout prose | `run-open.sh` only | 1 |
| `Merged:` | `pr_merge` | `pr_merge`, `run-open.sh` | OK |
| `Created:` | `task_brief` | git hook, `check_state`; `State.save` keeps it | OK |
| `Ruling:` | agent, driver | report, restore, objective | unchanged |
| `rulings.md` | `rulings.add` | `rulings.read` | OK |
| `needs=` | run-guard | `task_report` | OK |
| `.count` second field | run-guard | run-guard, `at.py` | OK |

## Evidence
- **Goal:** I found no new merge, protected-push or grant opening. Fence attacks were left to the security auditor.
- **Upgrade state:** old `.count` files and lease records parse. Armed runs without a grant become strict: the old stop form is sent back, and the cap still releases it. Old gate rows hit finding 2.
- **Lists:** the classes come from `grants.py`. The stale default line in `unattended-run/SKILL.md:118` is left to the prose reviewer.
- **Stuck stops:** I found no state that traps a run, since the cap of five still releases. The one new early end is the self-written `Awaiting merge:` line in finding 1.
- **Tests:** I scanned removed assertion lines only, not every changed assertion. Those I saw match changed behaviour. No tests were run.
- **Duplication:** finding 6. `cmd_stack` now shares `push_gate`.
- **Consequences 1 (callers):** `_unavailable`, `saved()`, `run_restore` and `note_blocking` callers match their new signatures.
- **Consequences 2 (helpers):** `grants.level` falls to `decide` for owner-started runs, so the extra repair rounds apply by default.
- **Consequences 3 (new paths):** auto gate, `pr ready` and service leases were read. Findings 2 and 4.
- **Consequences 4 (same invariant):** merge-wait state has a second reader family (finding 1).
- **Consequences 5 (failure logs):** peer failure text is reduced to a class. I saw no new raw persistence in what I read.
- **Consequences 6 (tests catching the bug):** the listed `review cap reached` assertions cover "used" and "off". I saw none for an unmoved base or `strict`.
