# Run size (629226f..HEAD)

| file | +/- |
|---|---|
| plugins/agents-core/hooks/block-dangerous-git.sh | +190/-0 |
| plugins/agents-core/hooks/block-write-sensitive.sh | +8/-0 |
| plugins/agents-core/hooks/hooks.codex.json | +10/-0 |
| plugins/agents-core/hooks/hooks.json | +8/-0 |
| plugins/agents-core/hooks/lib/run-open.sh | +33/-3 |
| plugins/agents-core/hooks/owner-grant.sh | +40/-0 |
| plugins/agents-core/hooks/run-guard.sh | +245/-11 |
| plugins/agents-core/hooks/tests/test-hooks.sh | +398/-0 |
| plugins/agents-core/lib/at.py | +97/-5 |
| plugins/agents-core/lib/grants.py | +380/-0 |
| plugins/agents-core/lib/peer.py | +39/-5 |
| plugins/agents-core/lib/pr_merge.py | +477/-0 |
| plugins/agents-core/lib/run_watch.py | +1/-0 |
| plugins/agents-core/lib/sup.py | +29/-2 |
| plugins/agents-core/lib/sup_ask.py | +84/-2 |
| plugins/agents-core/lib/sup_digest.py | +2/-0 |
| plugins/agents-core/lib/sup_guard.py | +13/-4 |
| plugins/agents-core/lib/sup_state.py | +2/-0 |
| plugins/agents-core/lib/sup_tick.py | +45/-8 |
| plugins/agents-core/lib/sup_workers.py | +49/-5 |
| plugins/agents-core/seed/settings.json | +5/-0 |
| plugins/agents-core/skills/execute-plan/SKILL.md | +19/-5 |
| plugins/agents-core/skills/execute-plan/references/run-state.md | +24/-3 |
| plugins/agents-core/skills/git-discipline/SKILL.md | +8/-3 |
| plugins/agents-core/skills/git-discipline/references/autonomy-levels.md | +21/-2 |
| plugins/agents-core/skills/unattended-run/SKILL.md | +11/-1 |
| plugins/agents-tasks/skills/complete-task/SKILL.md | +10/-0 |
| plugins/agents-tasks/skills/prepare-pack/SKILL.md | +6/-2 |
| plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py | +4/-2 |
| scripts/build.py | +6/-1 |
| scripts/tests/test-at.sh | +431/-3 |
| scripts/tests/test-codex-live.sh | +3/-1 |
| scripts/tests/test_codex_compat.py | +9/-0 |
| scripts/tests/test_sup_workers.py | +40/-0 |
| scripts/tests/test_task_brief.py | +4/-1 |

Total: +2751/-69. Test files carry about half; per-phase size.md files hold the flags and their reasons.
