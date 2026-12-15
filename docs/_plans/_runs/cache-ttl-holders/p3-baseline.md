# P3 baseline: RedMesh spend before the re-pin

Date: 2026-12-08. Window: 2026-12-01 to 2026-12-08 (7 days).

Command (from the template repo root):

    python3 scripts/study/session_spend.py --repo redmesh --since 2026-12-01 --until 2026-12-08

`--repo TEXT` keeps project folders under ~/.claude/projects whose name contains TEXT. RedMesh's folder is
`-home-vi-work-ratio1-projects-project-r1-redmesh`.

RedMesh's current agents-core pin: project-scope install 1.7.0 (gitCommitSha 05ebc701c8174a66a14e55680e8f403ce136265c,
lastUpdated 2026-09-25), per ~/.claude/plugins/installed_plugins.json, projectPath
/home/vi/work/ratio1/projects/project_r1_redmesh. Its .claude/settings.json enables agents-core@agents-template
without a version pin. A user-scope install at 1.28.0 also exists in the same record.

Output:

```
Explore                                  runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:implementer                  runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:plan-critic                  runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:researcher                   runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:reviewer                     runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:security-auditor             runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
agents-core:spec-validator               runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
general-purpose                          runs=0  cost=0  N=0  X=0  X/N=0.0  writes_1h=0  writes_5m=0  verdict=keep 5m
(main thread)                            sessions=2  context_median=89550  cost_per_active_day=795954
```
