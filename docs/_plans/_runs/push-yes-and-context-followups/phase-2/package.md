# P2 package

Worktree: .claude/worktrees/p2, HEAD f52b59933740350540ccc3c3b261ec90133be275 (uncommitted diff, nothing staged).
Files: plugins/agents-core/hooks/block-dangerous-git.sh, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/skills/git-discipline/SKILL.md.
Implementer checks: run-all.sh ok; test-hooks 1196/0; test-at 855/0; test-release 17/0; build.py ok, no generated file changed.
Evidence: report.md, diff.patch, size.md. Total: code net +2, tests net +1; Flagged: none.

Q1 BLOCKED message: yes, the deny message (block-dangerous-git.sh:288) still says 'at grant rule' bare, which fails on an old `at` on PATH.
The plan's P2 Done-when names only the `PARKED:` message, so it does not cover this; one-line fix if wanted, or a followup.
Q2 test-at: no real install touched. The line is printed by at.py cmd_update (line 1482) while the test mocks _run, installed_plugins, cli_plugin_inventory and shutil.which.
It is fixture output only (test-at.sh ~960-1076).
