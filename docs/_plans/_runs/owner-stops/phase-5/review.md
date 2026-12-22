## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: FAIL (the one-dispatch bound breaks under concurrency; the other checklist items are met)
Quality: FAIL
## Findings: 8 (C:1 I:4 M:3)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-5/review.md

Paths are under `plugins/agents-core/lib/` in the p5 worktree.

1. [C] (diff) peer.py:377-380, 994-999. Input: the auto gate's one dispatch times out, is killed, fails login or returns no verdict. Effect: the row keeps `runs: 0`, so `peer run` refuses ("one automatic dispatch") and `peer cap` refuses ("had 0 of 1"; `--early` needs a run). Only the owner's `--new-gate` gets out, although `cap` worked before the base moved. RETRY NOW and PARKED also tell the caller to rerun, and the driver does so (task_run.py:1080). Fix: let `cap` accept a spent `single` row, using the previous gate's reply; suppress the retry and park advice there; test it.
2. [I] (diff) peer.py:359-380. Input: two worktrees on two branches of one task, both gates spent, `peer run` started concurrently. Effect: the lock is per remote/target, so both read `used=0` and both dispatch. Fix: hold a store-wide lock across count and record.
3. [I] (diff) peer.py:362-363. Input: `git rebase --onto main~1 main` on a spent gate. Effect: an older merge base counts as "moved" and opens the auto gate. Fix: require `row["base"]` to be an ancestor of `now_base`; add a test.
4. [I] (diff) peer.py:879-895. Input: a normal gate and a brief that asks for no verdict line, or a reviewer that lists [C] findings and omits it. Effect: the run is never counted, so peer dispatches are unbounded (previously three). A short reply without status or verdict that mentions "authentication" is also classed `login` and discarded unsaved. Fix: cap uncounted replies per gate row; never classify a reply with parsed findings.
5. [I] (diff) task_objective.py:96-100. Input: `--max-rounds 1` (task_run.py:1258), policy cap 2, blocking count falling. Effect: rounds continue to 4, overrunning the caller's lower limit. Fix: bound the automatic ceiling by `limit + 2`, or extend only when the limit equals the policy cap.
6. [M] (diff) test_review_policy.py:615-621. The policy is committed only on HEAD. Dropping the base revision from `_auto_limit` still passes, so "stricter of base and HEAD" is untested.
7. [M] (diff) peer.py:520-523. `peer-failure.json` has no reader in `lib/`. `credits` after an already-notified park also sends no new notice, despite "reported at once".
8. [M] (adjacent) grants.py:468-500. Input: a corrupt task grant holding `strict`, with an armed run. Effect: `read_json` returns `{}` and the level reads `decide`, which now opens a gate. Fix: a broken record reads `strict`.

## Evidence
- Bound: the row is stored before dispatch and the format retry is skipped. An `--out` outside a run folder gets limit 0. A fabricated task reads `strict`. Worktrees share the store. Deleting `<common>/agents/peer-gates/` resets every budget (pre-existing).
- Refusals: `strict`, `auto_gates: 0`, same base, second request and unavailable peer have tests. `strict` is mocked, so level derivation is untested. An unreadable policy gives 0. Type, negative and unknown-key validation is present.
- Moved base: an empty commit or amend leaves the base unchanged. A same-tree rebase is refused by the content hash. For an older base, see 3.
- Note line: exact prefix, once per kind, written only on refusal. Nothing is written for `strict` or for an unmoved base with an unused gate, which matches the two listed reasons.
- Ceiling: the new-minimum rule has no off-by-one (`10,6,3,3` continues; `3,3,3` stops). The changed test expectation follows the plan and was not bent to the code.
- Implementer cap: reads the allowance, with a floor of 3. Met.
- Checks: I did not run tests; the pass counts are the implementer's.
- Consequences 1 (callers): `saved` has one caller. `allowance` and `converging` keep their signatures; their new behaviour reaches the driver and supervisor extensions. A repository with no policy gets `auto_gates` 1.
- Consequences 2 (helpers): `grants.level` defaults and errors, see 8.
- Consequences 3 (new paths): auto row, note, failure file; see 1 and 7.
- Consequences 4 (same invariant): see 2.
- Consequences 5 (failures): see 1 and 4. The failure file stores the harness's reason, not raw CLI output.
- Consequences 6 (test inputs): gaps are 1, 2, 3 and 6.
