# Size — phase 3 (BASE 382ae54 + phase 2 diff → phase worktree)

Measured by hand (`git diff --numstat`); `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Net | Kind |
|---|---|---|---|---|
| AGENTS.md | 78 | 80 | +2 | docs |
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 297 | 263 | −34 | skill text |
| plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md | 0 | 62 | +62 (new) | skill text |
| plugins/agents-core/skills/subagent-protocol/references/long-jobs.md | 0 | 12 | +12 (new) | skill text |
| plugins/agents-core/skills/subagent-protocol/references/research-dispatch.md | 0 | 10 | +10 (new) | skill text |
| plugins/agents-core/skills/unattended-run/SKILL.md | 278 | 248 | −30 | skill text |
| plugins/agents-core/skills/unattended-run/references/ask-everything.md | 0 | 37 | +37 (new) | skill text |
| plugins/agents-core/skills/unattended-run/references/readiness-check.md | 0 | 16 | +16 (new) | skill text |
| plugins/agents-tasks/skills/knowledge-base/SKILL.md | 375 | 293 | −82 | skill text |
| plugins/agents-tasks/skills/knowledge-base/references/component-contexts.md | 0 | 45 | +45 (new) | skill text |
| plugins/agents-tasks/skills/knowledge-base/references/external-context.md | 0 | 15 | +15 (new) | skill text |
| plugins/agents-tasks/skills/knowledge-base/references/source-material.md | 0 | 54 | +54 (new) | skill text |
| scripts/tests/test_codex_compat.py | 221 | 240 | +19 | test |

Total: +310 / −184, 13 files. Code net +0 (0 files). Test net +19 (1 files). Skill and reference text net +105 (11 files). Docs net +2 (1 files). Fixture net +0 (0 files).
Flagged: none

| Text file | `wc -m` | `wc -l` |
|---|---|---|
| unattended-run/SKILL.md (old) | 20619 | 278 |
| unattended-run/SKILL.md (new) | 17770 | 248 |
| unattended-run/references/ask-everything.md | 2473 | 37 |
| unattended-run/references/readiness-check.md | 1631 | 16 |
| subagent-protocol/SKILL.md (old) | 20068 | 297 |
| subagent-protocol/SKILL.md (new) | 17486 | 263 |
| subagent-protocol/references/dispatch-details.md | 2720 | 62 |
| subagent-protocol/references/long-jobs.md | 918 | 12 |
| subagent-protocol/references/research-dispatch.md | 580 | 10 |
| knowledge-base/SKILL.md (old) | 20503 | 375 |
| knowledge-base/SKILL.md (new) | 17767 | 293 |
| knowledge-base/references/component-contexts.md | 1304 | 45 |
| knowledge-base/references/external-context.md | 789 | 15 |
| knowledge-base/references/source-material.md | 1810 | 54 |

`SKILL.md` over 16,500 characters in the worktree (`wc -m`), largest first: `plugins/agents-core/skills/unattended-run/SKILL.md` 17770, `plugins/agents-tasks/skills/knowledge-base/SKILL.md` 17767, `plugins/agents-core/skills/subagent-protocol/SKILL.md` 17486, `plugins/agents-tasks/skills/supervise/SKILL.md` 17308, `plugins/agents-core/skills/execute-plan/SKILL.md` 16969.
