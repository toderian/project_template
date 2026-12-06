# P3 size vs Shape (diff against f1d1f1e)

| File | Added | Deleted | Net | Ceiling | Result |
|---|---|---|---|---|---|
| plugins/agents-core/hooks/block-dangerous-git.sh | 73 | 17 | +56 | net <= +60 | ok |
| plugins/agents-core/hooks/owner-grant.sh | 6 | 3 | +3 | +12 | ok |
| plugins/agents-core/lib/grants.py | 98 | 6 | +92 | with git_rules.py <= +70 | over |
| plugins/agents-core/lib/git_rules.py | 5 | 4 | +1 | (shared with grants.py) | counted above |
| plugins/agents-core/lib/pr_merge.py | 26 | 1 | +25 | +20/-4 | over |
| scripts/release.sh | 11 | 40 | -29 | net <= -30 | over by 1 |
| plugins/agents-core/hooks/tests/test-hooks.sh | 74 | 21 | +53 | <= +140 | ok |
| scripts/tests/test-release.sh | 7 | 31 | -24 | (pruned) | ok |
| scripts/tests/test_git_rules.py | 14 | 0 | +14 | (none stated) | ok |

Flagged: grants.py +92 (and git_rules.py +1) = +93 against +70.
Flagged: pr_merge.py +25/-1 against +20/-4.
Flagged: release.sh net -29 against at most -30 (one line short).
