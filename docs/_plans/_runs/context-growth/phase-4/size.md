# Size — phase 4 (BASE 382ae54 + phase 2 and phase 3 diffs → phase worktree)

Measured by hand (`git diff --numstat`).

| File | Added | Removed | Net | Kind |
|---|---|---|---|---|
| plugins/agents-core/hooks/tests/test-hooks.sh | 17 | 12 | +5 | test |
| plugins/agents-core/lib/context_doctor.py | 1 | 1 | +0 | code |
| plugins/agents-core/skills/execute-plan/SKILL.md | 1 | 1 | +0 | skill text |
| plugins/agents-core/skills/execute-plan/references/context-budget.md | 2 | 2 | +0 | skill text |
| scripts/build.py | 1 | 1 | +0 | code (comment) |

Total: +22 / −17, 5 files. Code net +0 (2 files). Test net +5 (1 files). Skill and reference text net +0 (2 files). Fixture net +0 (0 files).
Flagged: none

`plugins/agents-core/skills/execute-plan/SKILL.md`: `wc -m` 16969 before and after.

Files of phases 2 and 3 that phase 4 changed again: `plugins/agents-core/hooks/tests/test-hooks.sh`, `plugins/agents-core/skills/execute-plan/SKILL.md`. The other 18 files of those phases are byte-identical (`cmp`) to the base.
