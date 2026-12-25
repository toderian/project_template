# Size — phase 5 (BASE 382ae54 + phase 2, 3 and 4 diffs → phase 5 worktree)

Measured by hand (`git diff --numstat` between the two trees, `docs/_plans/` excluded); `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Added / removed | Net | Kind |
|---|---|---|---|---|---|
| plugins/agents-core/hooks/dispatch-mode.sh | 120 | 112 | +4 / −12 | −8 | code |
| plugins/agents-core/hooks/lib/dispatch-on.sh | 0 | 30 | +30 / −0 | +30 (new) | code |
| plugins/agents-core/hooks/require-subagent-status.sh | 151 | 188 | +55 / −18 | +37 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 3441 | 3542 | +101 / −0 | +101 | test |
| plugins/agents-core/skills/dispatch-first/SKILL.md | 116 | 118 | +2 / −0 | +2 | skill text |
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 256 | 257 | +5 / −4 | +1 | skill text |
| plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md | 72 | 84 | +12 / −0 | +12 | skill text |

Total: +209 / −34, 7 files. Code net +59 (3 files). Test net +101 (1 file). Skill text net +15 (3 files). Fixture net +0 (0 files).
Flagged: none

Brief estimate: runtime about 50 lines (measured net +59), tests about 80 lines (measured net +101), skill text a few lines.

| Skill file | `wc -m` | Limit |
|---|---|---|
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 16574 | 17,500 (set by the coordinator) |
| plugins/agents-core/skills/dispatch-first/SKILL.md | 7342 | 18,000 |

## Apply proof

On a clean temporary worktree at 382ae54:

```
for n in 2 3 4 5; do git apply --index docs/_plans/_runs/context-growth/phase-$n/diff.patch; done
git write-tree   # tree P
git diff --quiet <tree P> <tree of the phase 5 worktree> -- . ':(exclude)docs/_plans'
diff -rq --exclude=.git --exclude=_plans --exclude=__pycache__ <temporary worktree> <phase 5 worktree>
```

Result: all four patches applied; `git diff --quiet` exit 0; `diff -r` reported no difference. Identical for every file outside `docs/_plans/`.
