Verdict: PASS (blocking: 0)

1. **Duplication: gone.**
   - `armed_states()` is at `require-subagent-status.sh:37-50`. `armed_roots()` uses it at l.66 and `cap_check` at l.75. No `armed_run_dir()` is left.
   - `numstat` is +52/-12, net +40, which is exactly the plan's ceiling counted as net lines.
   - The plan wording ("at most +40 lines") is ambiguous. On an added-only count it is 52, and that count is the one the round-0 review used.
   - The growth that remains is the behaviour P3 requires:
     - `over_cap` and `CAP_WARN`, l.33-34.
     - `cap_check`, l.72-88: save with no overwrite, marker, refusal.
     - The type `case`, l.90-95: the status rule stays role-only while the cap applies to every type.
     - The `cap_check` call at l.135.
   - I found no line that can go without dropping a required behaviour. Treat it as justified.

2. **`armed_roots()` and the role-card status rule: unchanged.**
   - `armed_roots()` has the same inputs: `task` and `state` rows, `base` derivation, `code_repo` sed, and the `cd -P`. It only reads from a pipe now, `< <(armed_states)`.
   - `armed_states()` is defined before its first use at l.52.
   - The `|| [ -n "${kind}" ]` handling of a final line with no newline is kept.
   - The `STATUS_RE` branch and the missing-status refusal are untouched.
   - The only added line in that branch is `cap_check` at l.135, which was already in round 0.
   - A state or base path containing a tab would split wrongly. That is a rare case, not a regression, because the old code did not reach those paths either.

3. **Advisory 3: fixed and covered.**
   - Unarmed, over cap, `stop_hook_active=true`: `cap_check` returns at l.75 because `armed_states` is empty, before the ACTIVE warn at l.76. Silent.
   - The marker branch (l.54) warns only when `armed_states` is non-empty.
   - The new test (`cg8`, `cap-unarmed`, active) asserts `0:0`, meaning exit 0 and no stderr lines. The existing armed test `cg7` still asserts the warning (`0:1`), so both directions are covered.
   - The marker-branch silence at l.54 has no dedicated test. It is a one-clause guard and the same logic is exercised through `cap_check`. Minor, not blocking.

4. **Advisory 2: accepted for followups.** I see no one-line fix inside the existing mechanism, because nothing already ignores `replies/`.

## Status: DONE
Report: docs/_plans/_runs/push-yes-and-context-followups/phase-3/re-review-1.md