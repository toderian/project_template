## Status: DONE
## Verdict: PASS
## Findings: 1 (C:0 I:0 M:1)
1. [M] plugins/agents-core/lib/peer.py:337 — A writable run that replies `BLOCKED` after doing work is not counted. This is an uncounted edit path, and the doc only says the counter guards "against drift". The wording is acceptable, but the limit is not stated outright.

## Evidence
- S-I1 resolved. In peer.py:342-348, `RunError` sets `message=""`, and the empty-message branch calls `_count_run(FAILED)`. It then returns `MOVED_HEAD` if `_moved` else `UNAVAILABLE`. The test at test-at.sh:1218-1221 asserts the FAILED line. The ruling says the fix was mutation-checked.
- Q-M1 resolved: an empty reply takes the same branch (counted FAILED, exit 3 or 6).
- S-M2 and Q-M2 resolved: `state_front` (peer.py:252) requires a leading and a closing `---`. `implementer_peer` and `implementer_checkout` both use it. `IMPLEMENTER_RE` has no remaining match under plugins or scripts. test-at.sh:1162 covers the unclosed case (exit 2).
- Spec-M1 resolved: `implementer_checkout` requires `show-toplevel` to equal the resolved code dir (peer.py:295-296). test-at.sh:1215 covers it.
- Q-M4 resolved: the NEEDS_CONTEXT test asserts the count stays at 3 (test-at.sh:1228). Per the ruling it also asserts exit 0 and the status. I did not open that line.
- S-M3 documented: peer-check.md:126-127 says "a guard against drift, not against a peer that edits it". Exit 3 and 6 now mention that failed runs count.
- Q-M3 and Spec-M2 accepted with stated reasons. Spec-M3 (detached/HEAD-in-code_repo tests) is declined with a ruling under the no-overfix rule, so it is not left open.
- New-defect check: the `_count_run` and `_moved` helpers behave correctly. A `_moved` that returns True on the failure branch still prints the HEAD-moved notice, and the failure message was printed before it. No state change was found beyond the added `implementer-runs` line.
- I ran `bash scripts/tests/test-at.sh`: 567 passed, 0 failed.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-1/re-review-1.md