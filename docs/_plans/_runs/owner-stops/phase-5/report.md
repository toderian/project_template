## Status: DONE_WITH_CONCERNS

The P5 criteria and both round-2 additions are in `<p5 lane>`, uncommitted. All scoped checks pass.

## Test plan

Python tests are in `class GateExtensions` of `scripts/tests/test_review_policy.py`. Fixtures are temporary repos of a few files.

| Behaviour | Layer | Test |
|---|---|---|
| One dispatch on a moved base; same base and second request refused; cap stamp allowed after it | unit | `test_a_spent_gate_reopens_once_when_the_base_moves` |
| Strict level and `auto_gates: 0` refused; key validated | unit | `test_a_strict_run_or_a_policy_of_zero_opens_no_gate` |
| Note written once, only with no auto gate left | unit | `test_a_refusal_is_noted_once_only_when_no_auto_gate_is_left` |
| Findings carried; a verdictless dispatch spends the gate; a CLI not on PATH does not | unit | `test_an_auto_gate_carries_the_open_findings_and_is_spent_by_one_verdictless_dispatch` |
| Verdictless replies uncounted and classed | unit | `test_a_run_without_a_verdict_is_not_counted_and_its_failure_is_classed`, `test_the_class_comes_from_the_end_of_the_cli_output`, one `test-at.sh` case |
| Ceiling is cap plus two; new-minimum rule; policy wins | unit | `test_repairs_run_past_the_cap_only_while_the_count_reaches_new_minima`, `test_the_default_ceiling_is_the_cap_plus_two_and_a_policy_ceiling_wins` |
| Implementer cap follows phase allowance | unit | `test_a_granted_phase_extension_allows_a_fourth_implementer_run` |

One existing test changed: `test_a_cap_park_is_decide_only_while_a_supervisor_extension_is_open` now expects `decide` after `[4,2,2]` and `owner-only` one round later, because of the new-minimum rule.

## Changes (`plugins/agents-core/lib/`)

- **Auto gate:** `peer.py:326-380`. It is recorded before dispatch and skips the format retry (`:858`). Findings go into the brief at `:828`. `at peer cap` treats its cap as 1 (`:994`).
- **Note writer:** `peer.py:314-322`, called at `:367`. The line is `Note: review cap reached: <push|final> (auto gate used|auto gates off)`.
- **Uncounted and classed:** `peer.py:459-525` and `:878-895`. `credits` and `policy` are named in the printed output and the park notice.
- **Ceiling:** `review_policy.py:129`, `task_objective.py:86-150`.
- **`auto_gates` key:** `review_policy.py:62-130`.
- **Implementer cap:** `peer.py:650`, enforced at `:679`, inside the fence.

No new exit codes. New state:
- Push-gate row keys `base`, `open`, `task`, `single`.
- `<git-common-dir>/agents/peer-failure.json`.
- Policy key and `resolve()` field `auto_gates`.

Coordinator changes applied: my `grants.py` edits, exit 8, the no-retry park, the three-gate limit and the fix-after-FAIL trigger are all removed.

## Checks

- `python3 scripts/tests/test_review_policy.py`: 38 tests OK.
- `bash scripts/tests/test-at.sh`: 843 passed, 0 failed.
- `python3 scripts/tests/test_task_run.py` (extra): 88 OK, run before the dispatch-bound and note changes.
- `git diff --check`: clean.

```
 plugins/agents-core/lib/peer.py           | 223 ++++++++++++++++++++++++++----
 plugins/agents-core/lib/review_policy.py  |  17 ++-
 plugins/agents-core/lib/task_objective.py |  16 ++-
 scripts/tests/test-at.sh                  |  10 ++
 scripts/tests/test_review_policy.py       | 210 ++++++++++++++++++++++++++++
 5 files changed, 439 insertions(+), 37 deletions(-)
```

## Needed outside the fence

- **Driver stops at the old cap.** Re-read `task_objective.allowance(...)` after each `note_review` in `task_run.py` `phase_fix_loop` (also before the loop) and `task_phase.py` `verdicts`. Do the same after `note_blocking` in `task_run_final.py` `run_final`. Without this, the extra round needs a second invocation, and the exhausted gate may block it.
- **P8 prose:** `peer-check.md`, `scripted-driver.md` (ceiling default) and `review-gates.md`.

## CHANGELOG draft

- A spent push review gate allows one more review when the base has moved (`auto_gates`, default 1).
- A reply without a verdict is not counted, and peer failures are classified.
- Repair rounds may pass the cap by two while findings keep falling.
- The peer implementer limit follows a granted phase extension.

## Guesses

- A dispatch that fails (login, timeout) spends the auto gate. This follows the later "counting verdictless attempts" over the earlier "unavailable does not consume".
- `auto_gates` is read from `gates.push`, taking the stricter of base and HEAD.
- The level comes from the `--out` run folder.
- A verdictless reply is classed only when it is short and has no status line.
- Unclassified verdictless replies on a normal gate still have no bound.

## Status: DONE_WITH_CONCERNS
## Summary: One-dispatch auto gate, cap note, classed uncounted runs, cap-plus-two ceiling and allowance-based implementer cap.
## Concerns:
- **P3 may reject a valid stop.** A spent gate with an unmoved base and an unused auto gate writes no note, as specified. The same applies at `strict`.
- **Only push/final refusals write the note.** Phase, plan, integration and closeout caps have no auto gate and write nothing. P3 should not require the line for them.
- **No `state.md`, no note.** The same applies when `--out` is outside a run folder.
- **Strict reading of level.** Runs armed by a plan slug or `state.md` path read `strict`, so nothing extends there without an explicit grant.
- **Driver re-read** above.
## Files changed: `plugins/agents-core/lib/{peer,review_policy,task_objective}.py`, `scripts/tests/{test_review_policy.py,test-at.sh}`
## Not checked: `run-all.sh` and real peer CLIs (both forbidden); `test_task_run.py` was not rerun after the last changes; P3's guard against the note line; the native interactive repair flow records no blocking counts, so it gets no extra rounds.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-5/report.md
