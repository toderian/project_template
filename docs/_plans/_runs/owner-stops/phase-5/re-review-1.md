## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-5/re-review-1.md

## Evidence
Paths are under `plugins/agents-core/lib/`. Tests not run (read-only).

1. fixed: `peer.py:1026-1027` (cap), `:180-185` (no retry/park advice), `:374-375` (note).
2. fixed: `peer.py:349-394`. Lock spans count and record; `finally` releases it. Order is always nonblocking remote lock, then store lock: no deadlock.
3. fixed: `peer.py:370`.
4. fixed: `peer.py:400-403` (third counts), `:907-908` (findings saved).
5. fixed: `task_objective.py:97`, `task_run.py:1602`. Final gate ignores `--max-rounds`.
6. fixed: `grants.py:468-474`. Missing record behaves as before.
7. fixed: `task_run.py:1395,1444`, `task_phase.py:244`, `task_run_final.py:430,464`.
8. fixed: `scripts/tests/test_review_policy.py:740`.
9. fixed: `peer.py:137-148`; file gone. Docstring `peer.py:20` still names it.

**Early `peer cap`: not a real bypass.** At base, `cap` already stamped a spent gate after the base moved, with no new review. In-flight `cap` equals killing the dispatch, then `cap`, which finding 1 requires. No fix; requiring a recorded end would block the killed-dispatch case.

**`note_review`:** contained. The signature is unchanged; only `note_blocking` gains an optional argument. The final gate omits it, so behaves as before. `implementer_cap` (`peer.py:680`) still takes `max(cap, used)`, covering reserved waves.

**Plan text:** P5 says a verdictless reply "is not counted". The third now counts, as finding 4 ordered. Amend the plan line.

Consequences:
1. Callers of `saved`, `note_blocking`, `_unavailable`, `_park` are compatible.
2. `effective` readers get `strict` only for an existing unreadable record.
3. A forgiven reply now persists a row with `runs: 0`; `cap` still refuses it.
4. No new breaking path found.
5. Spent failures print the block and notify for `credits`/`policy`.
6. New tests target each bug; `task_phase.py` and `task_run_final.py` re-reads have none.
