# P1 size after fix round 2 (against HEAD c7972c3)

| File | Kind | Added | Removed |
|---|---|---|---|
| plugins/agents-core/lib/grants.py | code | 52 | 15 |
| plugins/agents-core/hooks/block-dangerous-git.sh | code | 4 | 2 |
| plugins/agents-core/hooks/owner-grant.sh | code | 3 | 0 |
| scripts/tests/test_git_rules.py | tests | 70 | 0 |
| plugins/agents-core/hooks/tests/test-hooks.sh | tests | 13 | 1 |

Code: +59 -17. Tests: +83 -1.

Total: code net +42, tests net +82

grants.py net change of this round alone: 0 (52/15 before and after; the round rewrote lines in place, so the count did not move). Tests grew by +6 (one new test in test_git_rules.py).

Paths: fix-2.md, diff-2.patch (269 lines), diff-fix-2.patch (55 lines, plain diff -u; interdiff not installed), size-fix-2.md.
State: two Notes appended.
