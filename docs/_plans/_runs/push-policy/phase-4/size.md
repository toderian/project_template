# P4 size (git diff 336f892, excluding docs/_plans/_runs)

| File | Added | Deleted | Net |
|---|---|---|---|
| plugins/agents-core/lib/grants.py | 4 | 41 | -37 |
| plugins/agents-core/hooks/block-dangerous-git.sh | 5 | 8 | -3 |
| plugins/agents-core/hooks/owner-grant.sh | 1 | 1 | 0 |
| plugins/agents-core/hooks/tests/test-hooks.sh | 2 | 8 | -6 |
| scripts/tests/test_sup_ask.py | 6 | 13 | -7 |
| AGENTS.md | 1 | 1 | 0 |
| plugins/agents-core/seed/AGENTS.md | 4 | 4 | 0 |
| plugins/agents-core/skills/execute-plan/SKILL.md | 1 | 1 | 0 |
| plugins/agents-core/skills/git-discipline/SKILL.md | 29 | 29 | 0 |
| plugins/agents-core/skills/git-discipline/references/autonomy-levels.md | 6 | 5 | +1 |
| plugins/agents-core/skills/unattended-run/SKILL.md | 2 | 2 | 0 |
| CHANGELOG.md | 25 | 0 | +25 |

Totals (refreshed after the re-review fixes):
- Code: +18 / -71, net -53. The lib grants module alone is -37: meets net -35 or lower.
- Text excluding CHANGELOG.md (6 files): +43 / -42, net +1 against a target of about -20. Flagged: positive; the file with a net change is git-discipline/references/autonomy-levels.md (+1), the others net 0.
- CHANGELOG.md: +25 / -0, net +25.

Flagged: text net is +1, not negative.
