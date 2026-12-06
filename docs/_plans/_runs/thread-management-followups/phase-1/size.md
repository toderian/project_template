# P1 size

```
 CHANGELOG.md                                                | 11 +++++++++++
 plugins/agents-core/agents/execution-worker.md              |  3 ++-
 plugins/agents-core/agents/implementer.md                   |  1 +
 plugins/agents-core/codex/agents/execution-worker.toml      |  3 ++-
 plugins/agents-core/codex/agents/implementer.toml           |  1 +
 plugins/agents-core/hooks/coordinator-tools.sh              |  2 +-
 plugins/agents-core/hooks/tests/test-hooks.sh               |  2 +-
 plugins/agents-core/skills/dispatch-first/SKILL.md          |  9 ++++++++-
 plugins/agents-core/skills/execute-plan/SKILL.md            |  7 ++++---
 plugins/agents-core/skills/execute-plan/references/rungs.md |  2 +-
 .../skills/execute-plan/references/runtime-claude.md        |  6 +++---
 plugins/agents-core/skills/subagent-protocol/SKILL.md       | 13 ++++++++-----
 12 files changed, 43 insertions(+), 17 deletions(-)
```

Sources only (agent cards, hook, hook test, skills and references; excluding CHANGELOG, generated tomls, docs), after the four wording fixes:
- plugins/agents-core/agents/execution-worker.md: +2 -1
- plugins/agents-core/agents/implementer.md: +1 -0
- plugins/agents-core/hooks/coordinator-tools.sh: +1 -1
- plugins/agents-core/hooks/tests/test-hooks.sh: +1 -1
- plugins/agents-core/skills/dispatch-first/SKILL.md: +8 -1
- plugins/agents-core/skills/execute-plan/SKILL.md: +4 -3
- plugins/agents-core/skills/execute-plan/references/rungs.md: +1 -1
- plugins/agents-core/skills/execute-plan/references/runtime-claude.md: +3 -3
- plugins/agents-core/skills/subagent-protocol/SKILL.md: +8 -5

Added 29, deleted 16, net +13 lines.

Shape ceiling: net +22 lines; coordinator-tools.sh and test-hooks.sh change one line each.
Result: within the ceiling.
