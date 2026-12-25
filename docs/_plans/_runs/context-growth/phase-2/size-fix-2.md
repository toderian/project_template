# Size — phase 2 fix 2 (tree of fix-1.patch → phase 2 worktree)

Measured by hand (`git diff --numstat` between the two trees); `at task size` needs a run under `docs/tasks_manager`.
`skill/` is `plugins/agents-core/skills/execute-plan/`.

| File | Before | After | Added | Removed | Net | Kind |
|---|---|---|---|---|---|---|
| plugins/agents-core/hooks/run-guard-remind.sh | 20 | 20 | 1 | 1 | 0 | code |
| skill/SKILL.md | 226 | 230 | 20 | 16 | +4 | skill text |
| skill/references/phase-loop.md | 118 | 117 | 2 | 3 | −1 | skill text |
| skill/references/run-to-end.md | 21 | 19 | 0 | 2 | −2 | skill text |
| skill/references/start-steps.md | 91 | 90 | 4 | 5 | −1 | skill text |

Total: +27 / −27, 5 files. Code net +0 (1 file). Test net +0 (0 files). Skill and reference text net +0 (4 files). Fixture net +0.
Flagged: SKILL.md +4 — a fix round grew the file this phase shrinks; the reason claimed in report.md is the restored rules.

| Text file after fix 2 | `wc -m` | `wc -l` |
|---|---|---|
| SKILL.md | 16969 | 230 |
| references/start-steps.md | 6644 | 90 |
| references/phase-loop.md | 8808 | 117 |
| references/final-steps.md | 7448 | 99 |
| references/run-to-end.md | 1199 | 19 |
