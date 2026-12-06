# P4 followups

- CHANGELOG.md has no entry yet. The release note must say the coordinator budget is now on by default.
- The `PreToolUse` `Agent` matcher is dead in Codex (harmless; the Codex manifest follows hooks.json).
- No live-session check of the `Agent` matcher; only fixture payloads and a `jq` check of hooks.json.
- An armed Codex coordinator also gets the 110k budget (documented in context-budget.md).
