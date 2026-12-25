# Size — phase 2 (BASE 382ae54 → phase 2 worktree)

Measured by hand (`git diff --numstat`); `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Net | Kind |
|---|---|---|---|---|
| plugins/agents-core/hooks/run-guard-remind.sh | 19 | 20 | +1 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 3431 | 3434 | +3 | test |
| plugins/agents-core/skills/execute-plan/SKILL.md | 413 | 182 | −231 | skill text |
| plugins/agents-core/skills/execute-plan/references/final-steps.md | 0 | 103 | +103 (new) | skill text |
| plugins/agents-core/skills/execute-plan/references/phase-loop.md | 0 | 122 | +122 (new) | skill text |
| plugins/agents-core/skills/execute-plan/references/run-to-end.md | 0 | 34 | +34 (new) | skill text |
| plugins/agents-core/skills/execute-plan/references/start-steps.md | 0 | 96 | +96 (new) | skill text |

Total: +415 / −287, 7 files. Code net +1 (1 files). Test net +3 (1 files). Skill and reference text net +124 (5 files). Fixture net +0 (0 files).
Flagged: none

| Text file | `wc -m` | `wc -l` |
|---|---|---|
| SKILL.md (old) | 35119 | 413 |
| SKILL.md (new) | 12164 | 182 |
| references/start-steps.md | 7490 | 96 |
| references/phase-loop.md | 9419 | 122 |
| references/final-steps.md | 7657 | 103 |
| references/run-to-end.md | 3203 | 34 |
