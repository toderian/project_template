# Size — whole change (382ae54 → final tree)

Measured by hand (`git diff --numstat`, `docs/_plans/` excluded). `docs` holds `AGENTS.md`, `CHANGELOG.md`, `README.md` and the seed `AGENTS.md`.

Final tree: 9f7d391a29a228f00f41a583089a3c9d24ee67ac

| Area | Files | Added | Removed | Net |
|---|---|---|---|---|
| lib | 4 | 324 | 2 | +322 |
| hooks | 4 | 96 | 31 | +65 |
| other code | 1 | 2 | 1 | +1 |
| skills | 18 | 759 | 493 | +266 |
| tests | 4 | 397 | 22 | +375 |
| docs | 4 | 29 | 11 | +18 |

Total: +1607 / −560, 35 files. Code net +388 (9 files). Test net +375. Skill and reference text net +266. Docs net +18.
Flagged: none
Note: PR size 35 files, +1607 / −560 lines; split candidate: yes, 15 or more files; the five changes are separate commits and could be separate pull requests (most added lines are skill text moved into references).

| File | Added | Removed | Net | Area |
|---|---|---|---|---|
| AGENTS.md | 2 | 0 | +2 | docs |
| CHANGELOG.md | 20 | 0 | +20 | docs |
| README.md | 2 | 1 | +1 | docs |
| plugins/agents-core/hooks/dispatch-mode.sh | 4 | 12 | -8 | hooks |
| plugins/agents-core/hooks/lib/dispatch-on.sh | 30 | 0 | +30 | hooks |
| plugins/agents-core/hooks/require-subagent-status.sh | 60 | 18 | +42 | hooks |
| plugins/agents-core/hooks/run-guard-remind.sh | 2 | 1 | +1 | hooks |
| plugins/agents-core/hooks/tests/test-hooks.sh | 154 | 14 | +140 | tests |
| plugins/agents-core/lib/at.py | 16 | 0 | +16 | lib |
| plugins/agents-core/lib/context_doctor.py | 1 | 1 | +0 | lib |
| plugins/agents-core/lib/context_profile.py | 306 | 0 | +306 | lib |
| plugins/agents-core/seed/AGENTS.md | 5 | 10 | -5 | docs |
| plugins/agents-core/skills/dispatch-first/SKILL.md | 3 | 1 | +2 | skills |
| plugins/agents-core/skills/execute-plan/SKILL.md | 110 | 293 | -183 | skills |
| plugins/agents-core/skills/execute-plan/references/context-budget.md | 2 | 2 | +0 | skills |
| plugins/agents-core/skills/execute-plan/references/final-steps.md | 99 | 0 | +99 | skills |
| plugins/agents-core/skills/execute-plan/references/phase-loop.md | 117 | 0 | +117 | skills |
| plugins/agents-core/skills/execute-plan/references/run-to-end.md | 19 | 0 | +19 | skills |
| plugins/agents-core/skills/execute-plan/references/start-steps.md | 90 | 0 | +90 | skills |
| plugins/agents-core/skills/subagent-protocol/SKILL.md | 24 | 63 | -39 | skills |
| plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md | 83 | 0 | +83 | skills |
| plugins/agents-core/skills/subagent-protocol/references/long-jobs.md | 12 | 0 | +12 | skills |
| plugins/agents-core/skills/subagent-protocol/references/research-dispatch.md | 10 | 0 | +10 | skills |
| plugins/agents-core/skills/unattended-run/SKILL.md | 12 | 40 | -28 | skills |
| plugins/agents-core/skills/unattended-run/references/ask-everything.md | 37 | 0 | +37 | skills |
| plugins/agents-core/skills/unattended-run/references/readiness-check.md | 16 | 0 | +16 | skills |
| plugins/agents-tasks/skills/knowledge-base/SKILL.md | 11 | 94 | -83 | skills |
| plugins/agents-tasks/skills/knowledge-base/references/component-contexts.md | 45 | 0 | +45 | skills |
| plugins/agents-tasks/skills/knowledge-base/references/external-context.md | 15 | 0 | +15 | skills |
| plugins/agents-tasks/skills/knowledge-base/references/source-material.md | 54 | 0 | +54 | skills |
| scripts/build.py | 1 | 1 | +0 | lib |
| scripts/tests/run-all.sh | 2 | 1 | +1 | other code |
| scripts/tests/test_codex_compat.py | 19 | 0 | +19 | tests |
| scripts/tests/test_context_profile.py | 211 | 0 | +211 | tests |
| scripts/tests/test_lease.py | 13 | 8 | +5 | tests |

## Proof of the final tree

- Built on `0f10f7c` with `git apply --3way --index` of the phase 2 to 6 patches, in order: no conflicts.
- Against the tree of the old phase worktree, the only differences are in files that `382ae54..0f10f7c` changed (that set includes files under `docs/_plans/`). Outside `docs/_plans/` they are `test-hooks.sh`, `at.py`, `context_profile.py`, the seed `AGENTS.md`, `run-all.sh`, `test_context_profile.py` and `test_lease.py`, and in each the added and removed lines equal those of the three commits.
- `bash -n` on the five `.sh` files the patches changed: ok.
- `python3 scripts/build.py --check`: `build: ok`.
