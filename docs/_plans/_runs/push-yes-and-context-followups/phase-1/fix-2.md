Both advisories are fixed, and `run-all.sh` passes. The Write tool refused the report file again, so `phase-1/fix-2.md` does not exist and the execution worker needs to save this reply there.

**What changed, in `plugins/agents-core/lib/grants.py`**
- **Security finding 1 (`names` set in `_yes_ref`):** the parked-ref names now drop every filler word and yes word. They also strip the leading `v` only when a digit follows, so branch `vendor` no longer matches "endor". A ref named `it` or `release` can no longer turn "yes push it" into a named yes.
- **Reviewer advisory 1 (guard in `answer()`):** the guard now reads `ancestor != harness_pid() or not harness_pid() or age >= REF_TTL`. The entry is dropped when the PID differs or is 0. The existing other-PID test covers the differing case.
- **Other low findings:** `review-security.md` contains no other low findings, only finding 1, the Q1 to Q6 answers and a note on a changed test expectation. Nothing was left over.

**Test added, in `scripts/tests/test_git_rules.py`**
- `test_a_ref_named_like_a_filler_word_never_makes_a_yes_named`: refs `it` and `release` are parked and the entry is stale. "yes push it" releases nothing and returns only the `Parked:` hint.

**Test results**
- `python3 scripts/tests/test_git_rules.py`: 25 tests OK.
- `bash scripts/tests/run-all.sh` (under `at job run --wait`): `run-all: ok`.

## Status: DONE

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-1/fix-2.md (not written)