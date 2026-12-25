# Size — phase 2 fix 1 (pre-fix-1.patch snapshot → phase 2 worktree)

Measured by hand (`git diff --numstat` between the two trees); `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Added | Removed | Net | Kind |
|---|---|---|---|---|---|---|
| plugins/agents-core/hooks/run-guard-remind.sh | 20 | 20 | 2 | 2 | 0 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 3434 | 3436 | 3 | 1 | +2 | test |
| plugins/agents-core/skills/execute-plan/SKILL.md | 182 | 226 | 69 | 25 | +44 | skill text |
| plugins/agents-core/skills/execute-plan/references/final-steps.md | 103 | 99 | 3 | 7 | −4 | skill text |
| plugins/agents-core/skills/execute-plan/references/phase-loop.md | 122 | 118 | 6 | 10 | −4 | skill text |
| plugins/agents-core/skills/execute-plan/references/run-to-end.md | 34 | 21 | 11 | 24 | −13 | skill text |
| plugins/agents-core/skills/execute-plan/references/start-steps.md | 96 | 91 | 8 | 13 | −5 | skill text |

Total: +102 / −82, 7 files. Code net +0 (1 file). Test net +2 (1 file). Skill and reference text net +18 (5 files). Fixture net +0.
Flagged: SKILL.md +44 — a fix round grew the file this phase shrinks; the reason claimed in report.md is that limits and turn-end rules moved into it from the references under the round's ruling (findings 1-5, 7, 8).

| Text file after the fix | `wc -m` | `wc -l` |
|---|---|---|
| SKILL.md | 16466 | 226 |
| references/start-steps.md | 6758 | 91 |
| references/phase-loop.md | 8948 | 118 |
| references/final-steps.md | 7448 | 99 |
| references/run-to-end.md | 1383 | 21 |
