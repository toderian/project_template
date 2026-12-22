## Status: DONE
## Verdict: PASS
## Categories checked: A01, A05, A06, A08, A09, A10, ASI02, ASI05
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/re-review-1-security.md

Static review; no tests run. Paths: `<p7 lane>/plugins/agents-core/lib/`.

## Items
- 1: fixed, sup.py:309-314
- 2: fixed, sup.py:127-129
- 3: partly, lease.py:461-474; services fixed, F1 remains
- 5: fixed, lease.py:360, 428, 453-458, 534-536
- 6: fixed, lease.py:499-513
- 7: fixed, lease.py:979-980
- 11: fixed, lease.py:184, 499, 507
- 12: fixed, lease.py:152, 987
- 13: fixed, lease.py:561-562
- 14: fixed, lease.py:181-189, 204, 606
- 15: partly, reserve_work_item.sh:138, 149, 187, 303, 311; overflow fixed, F2 remains

## Checks
- (a) Only lease.py:515 sends a real signal to a recorded pid. Its checks sit directly above, at 499-507. Lines 84 and 487 send signal 0; 653 signals its own child.
- (b) A copied token passes `swap`, but forging one needs write access to the lease directory, which already allows deletion. Normal takeovers create new tokens.
- (c) Identity is the main worktree path, so a second clone is refused. A forged `root` passes, but commands always come from the caller's checkout. Linked worktrees pass, including one on an unreviewed branch.
- (d) Holds: no write-back, and a failed status refuses. Exception: F4.
- (e) Holds: the plain listing executes nothing.

## Findings
No High or Critical. Follow-ups:
1. [I] (adjacent) lease.py:313: `run_restore` writes "owed" without a token check; a late failure can overwrite a newer plain hold.
2. [M] (diff) reserve_work_item.sh:187: `AUTH-999999999` on a branch yields a 10-digit ID, whose high-water mark is then ignored; checkouts can duplicate IDs.
3. [I] (adjacent) sup.py:299-310: a failed landing's `reset --hard` discards tracked edits made meanwhile, and ledger files created during the sync.
4. [M] (diff) sup.py:142: an untracked symlink named exactly `docs/areas` escapes the prefix check; the sync could write through it.
5. [M] (adjacent) lease.py:992: `what` is printed without `printable`.

## Tests at risk: none; changed assertions follow the new rules.
## Summary: PASS; the earlier High is fixed.
