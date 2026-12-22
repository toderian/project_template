Peer: codex (model gpt-6.2-astra, effort high), role plan-critic, 2026-12-22T13:54:10

## Status: DONE_WITH_CONCERNS
## Verdict: REVISE

### Round-one findings

Plan lines refer to `docs/_plans/owner-stops.md` revision 2. Source lines refer to HEAD `a62a24d`. The second reviewer’s report was absent from the named directory. Its findings below use the plan’s recorded dispositions.

| Finding | Disposition | Evidence and required plan edit |
|---|---|---|
| F4/F7 — Git and shell guards | Partly | Lines 94–109 add interpreter, scratch and foreign-commit denials. Reflog membership proves a checkout saw a commit, not who owns it. HEAD records `Stack:` after creating the branch (`pr_merge.py:454–456`). Require equivalent run-creation evidence bound to the code repository, or retain the stack-only exception. Test a pre-existing shared branch whose commits appear locally. |
| F9/F10 — Release and restart | Resolved | Lines 44–45 remove release and restart. HEAD retains the refusal cap (`run-guard.sh:524`). Line 144 requires closeout evidence and names the missing-closeout denial (`run-open.sh:45`). |
| F11 — Review authority | Partly | Lines 171–176 carry findings and deny repeat gates. **Default-on is unacceptable as written.** A fresh push gate resets its counter and allows three counted peer runs by default (`peer.py:278–284`, `review_policy.py:15`). Verdictless attempts have no stated bound. Default to zero or enforce one additional dispatch per task/kind, including retries. Across six eligible kinds that would mean at most six extra dispatches. |
| F5/F6 — Settings ownership | Partly | Lines 187–191 put adoption in `init`. Seed history cannot establish who added an identical downstream string. HEAD removes by value (`at.py:459–461`). Preserve ambiguous entries, warn, and test the identical owner-authored case. |
| F16 — Landing and reservation | Partly | Lines 205–207 retain tracked-file refusal. Limit relaxation explicitly to the landing checkout. Test that an existing untracked ledger page stays outside the commit (`sup.py:258`) and a dirty worker survives cleanup (`sup.py:477`). Ref scans miss concurrent uncommitted reservations when shared state is unwritable (`reserve_work_item.sh:152–155`). Refuse allocation then. |

### Scores

| Axis | Score | Delta | Evidence |
|---|---:|---:|---|
| Assumption audit | 1 | 0 | Claimed one-run cost at line 51 conflicts with push accounting. |
| Scope creep | 4 | +2 | Lines 42–48 narrow existing commands and remove guard release. |
| Existing solutions | 4 | +2 | Source search confirms reusable push-hook invocation at `pr_merge.py:477–484`. |
| Minimalism | 3 | +1 | Existing commands reused, phase size ceilings still absent. |
| Uncertainty | 2 | 0 | Lines 171–176 bound gates but leave dispatch cost open. |
| **Composite** | **2.8** | **+1.0** | **REVISE** |

### Remaining blocking edits

1. **Keep exhaustion reportable.** Line 141 rejects `review cap` even when line 172 refuses another gate. Permit the owner stop once allowance is exhausted. Test both outcomes. HEAD recognizes this item at `grants.py:516`.
2. **Make `pr ready` retryable.** Line 74 promises an idempotent arbitrary bump. Existing checklists are optional prose (`git-discipline/SKILL.md:46–49`), and `at check` requires committed changes (`check.py:398–401`). Specify observable bump completion and the checked commit. Test retry after bump succeeds and push fails.
3. **Assign guard coverage.** Give P3 the shared-default assertion and supervisor reader (`test-at.sh:3118–3121`, `sup_ask.py:459`). For P2’s new memory-write permission, require a denial for a path resolving outside that directory. HEAD already resolves paths for coordinator reads (`coordinator-tools.sh:155`).
