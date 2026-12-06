# P3 size after fix round 1 (git diff f1d1f1e, full P3 diff)

| File | Added | Deleted | Net | Ceiling | Result |
|---|---|---|---|---|---|
| plugins/agents-core/hooks/block-dangerous-git.sh | 118 | 28 | +90 | net <= +60 | over |
| plugins/agents-core/hooks/owner-grant.sh | 7 | 3 | +4 | +12 | ok |
| plugins/agents-core/lib/grants.py | 106 | 6 | +100 | with git_rules.py <= +70 | over |
| plugins/agents-core/lib/git_rules.py | 15 | 5 | +10 | (shared with grants.py) | counted above |
| plugins/agents-core/lib/pr_merge.py | 25 | 8 | +17 | +20/-4 | ok net; 8 deleted vs 4 |
| scripts/release.sh | 11 | 40 | -29 | net <= -30 | over by 1 |
| plugins/agents-core/hooks/tests/test-hooks.sh | 159 | 21 | +138 | <= +140 | ok net; added 159 |
| scripts/tests/test-at.sh | 35 | 0 | +35 | (none stated) | ok |
| scripts/tests/test-release.sh | 7 | 31 | -24 | (pruned) | ok |
| scripts/tests/test_git_rules.py | 69 | 1 | +68 | (none stated) | ok |

Flagged: block-dangerous-git.sh +118/-28 (net +90) against net +60.
Flagged: grants.py +106/-6 plus git_rules.py +10 = net +110 against +70 (grants.py alone +100).
Flagged: pr_merge.py +25/-8 (net +17): within +20 net, deletions exceed the -4 reference.
Flagged: test-hooks.sh +159/-21 (net +138): added lines exceed 140, net is within.
Flagged: release.sh net -29 against at most -30 (unchanged, one line short).
