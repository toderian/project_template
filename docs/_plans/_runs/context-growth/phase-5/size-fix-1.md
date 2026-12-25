# Size — phase 5 fix round 1 (`pre-fix-1.patch` state → phase 5 worktree)

Measured by hand (`git diff --numstat` between the two trees; `CHANGELOG.md`, `README.md` and `docs/_plans/` excluded).

| File | Added | Removed | Net | Kind |
|---|---|---|---|---|
| plugins/agents-core/hooks/require-subagent-status.sh | 8 | 3 | +5 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 29 | 0 | +29 | test |
| plugins/agents-core/skills/dispatch-first/SKILL.md | 1 | 1 | +0 | skill text |
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 2 | 1 | +1 | skill text |
| plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md | 1 | 2 | −1 | skill text |

Total: +41 / −7, 5 files. Code net +5 (1 file). Test net +29 (1 file). Skill text net +0 (3 files). Fixture net +0 (0 files).
Flagged: none
Note: Phase 5 fix 1: code net +5 (plugins/agents-core/hooks/require-subagent-status.sh)

| Skill file | `wc -m` | Limit |
|---|---|---|
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 16715 | 17,500 (set by the coordinator) |
| plugins/agents-core/skills/dispatch-first/SKILL.md | 7342 | 18,000 |

Phase 5 as a whole after the fix (`diff.patch`): +244 / −35, 7 files; code net +64 (3 files), test net +130 (1 file), skill text net +15 (3 files).
