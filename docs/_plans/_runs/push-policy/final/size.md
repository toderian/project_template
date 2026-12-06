# Whole-run size (git diff --numstat ba5e0bf HEAD, excluding docs/_plans/_runs)

| File | Added | Deleted | Net | Class |
|---|---|---|---|---|
| plugins/agents-core/hooks/block-dangerous-git.sh | 126 | 37 | +89 | code |
| plugins/agents-core/hooks/owner-grant.sh | 7 | 3 | +4 | code |
| plugins/agents-core/lib/at.py | 41 | 1 | +40 | code |
| plugins/agents-core/lib/git_rules.py (new) | 110 | 0 | +110 | code |
| plugins/agents-core/lib/grants.py | 139 | 48 | +91 | code |
| plugins/agents-core/lib/pr_merge.py | 25 | 8 | +17 | code |
| scripts/release.sh | 11 | 40 | -29 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 168 | 29 | +139 | test |
| scripts/tests/run-all.sh | 1 | 0 | +1 | test |
| scripts/tests/test-at.sh | 35 | 0 | +35 | test |
| scripts/tests/test-release.sh | 7 | 31 | -24 | test |
| scripts/tests/test_git_rules.py (new) | 229 | 0 | +229 | test |
| scripts/tests/test_sup_ask.py | 6 | 13 | -7 | test |
| AGENTS.md | 1 | 1 | 0 | text |
| CHANGELOG.md | 25 | 0 | +25 | text |
| plugins/agents-core/seed/AGENTS.md | 4 | 4 | 0 | text |
| plugins/agents-core/skills/execute-plan/SKILL.md | 1 | 1 | 0 | text |
| plugins/agents-core/skills/git-discipline/SKILL.md | 29 | 29 | 0 | text |
| plugins/agents-core/skills/git-discipline/references/autonomy-levels.md | 6 | 5 | +1 | text |
| plugins/agents-core/skills/unattended-run/SKILL.md | 2 | 2 | 0 | text |

## Totals

| Class | Added | Deleted | Net |
|---|---|---|---|
| Code (plugins/, scripts/, non-test) | 459 | 137 | +322 |
| Tests | 446 | 73 | +373 |
| Text (.md) | 68 | 42 | +26 (+1 without CHANGELOG.md) |

## Ceilings

The plan states no whole-run ceiling. It states per-phase Shapes only (plan lines 226-251):
- P2: git_rules.py <= 150; at.py <= +70; grants.py set_rule <= +30; test_git_rules.py <= +140.
- P3: block-dangerous-git.sh net <= +60; grants.py + git_rules.py <= +70; owner-grant.sh +12; pr_merge.py +20/-4; release.sh net <= -30; hook tests <= +140.
- P4: grants.py >= -35 net; text net about -20; tests pruned.

## Per-phase flags (copied from the phase size files)

phase-2/size.md: Flagged: none. (State.md note: test_git_rules.py grew to 159 lines against 140 after review fixes; at HEAD the file is 229 lines after P3 additions.)

phase-3/size-fix-1.md:
- Flagged: block-dangerous-git.sh +118/-28 (net +90) against net +60.
- Flagged: grants.py +106/-6 plus git_rules.py +10 = net +110 against +70 (grants.py alone +100).
- Flagged: pr_merge.py +25/-8 (net +17): within +20 net, deletions exceed the -4 reference.
- Flagged: test-hooks.sh +159/-21 (net +138): added lines exceed 140, net is within.
- Flagged: release.sh net -29 against at most -30 (unchanged, one line short).

phase-4/size.md:
- Flagged: text net is +1, not negative (target about -20), excluding CHANGELOG.md; CHANGELOG.md +25.
- grants.py -37 meets the -35 target.
