# P5 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL) and the lane's own report ("Needed outside the fence"). Paths are under
`plugins/agents-core/lib/` unless a directory is given. Fix every item in one round; run only the scoped tests.

## Blocking

1. `peer.py:377-380, 994-999` — the automatic gate's one dispatch times out, is killed, fails login or returns no
   verdict: the row keeps `runs: 0`, `peer run` refuses ("one automatic dispatch") and `peer cap` refuses ("had 0
   of 1"), so only the owner's `--new-gate` gets out, although `cap` worked before the base moved. RETRY NOW and
   PARKED also tell the caller to rerun, and the driver does (`task_run.py:1080`). Fix: `peer cap` accepts a
   spent `single` row, using the previous gate's reply; the retry and park advice are not printed for a spent
   automatic gate; the refusal writes the `Note: review cap reached:` line. Test the whole path.
2. `peer.py:359-380` — two worktrees on two branches of one task, both gates spent, `peer run` started
   concurrently: the lock is per remote and target, both read `used=0`, both dispatch. Fix: one store-wide lock
   held across the count and the record. Test with two rows of one task.

## Important

3. `peer.py:362-363` — `git rebase --onto main~1 main` on a spent gate: an older merge base counts as "moved".
   Fix: the recorded `base` must be an ancestor of the new base. Test it.
4. `peer.py:879-895` — on a normal gate a reply without a verdict line is never counted, so peer dispatches are
   unbounded (three before). A short reply that mentions "authentication" is classed `login` and discarded
   unsaved. Fix: uncounted replies are capped per gate row (two; the next one counts); a reply with parsed
   findings is never classified as a failure and is always saved. Test both.
5. `task_objective.py:96-100` — `--max-rounds 1` (`task_run.py:1258`) with policy cap 2 and a falling blocking
   count runs to four rounds, past the caller's lower limit. Fix: the automatic ceiling applies only when the
   caller's limit equals the policy cap; a lower caller limit is final. Test it.
6. `grants.py:468-500` (yours: the non-item part of the file) — a corrupt task grant that held `strict`, with an
   armed run: `read_json` returns `{}` and the level reads `decide`, which now opens a gate. Fix: a grant record
   that exists and cannot be read gives `strict`. Test it.
7. The driver stops at the old cap (your report). Now inside your fence, for this re-read only:
   `task_run.py` `phase_fix_loop` (after each `note_review` and before the loop), `task_phase.py` `verdicts`,
   `task_run_final.py` `run_final` (after `note_blocking`): read `task_objective.allowance(...)` again. Touch
   nothing else in those files; another lane edits `task_run.py` elsewhere. Add one driver test and run
   `python3 scripts/tests/test_task_run.py`.

## Minor

8. `scripts/tests/test_review_policy.py:615-621` — the policy is committed only on HEAD; dropping the base
   revision from `_auto_limit` still passes. Add the base-stricter-than-HEAD case.
9. `peer.py:520-523` — `peer-failure.json` has no reader. Remove the file, or make `at peer status` (or the
   existing status output) print it; and send the notice for `credits` and `policy` also after a park that was
   already notified.

## Decided, not a finding

- The note line is written for push and final refusals only; phase, plan, integration and closeout caps have no
  automatic gate. P3's guard keys on the line for `review cap` at level `decide` and `full`; at those levels a
  phase cap is ruled by the coordinator, not stopped on.
