# P4 findings, round 1

Verbatim from review.md (Verdict FAIL):

Findings:
1. **Blocking (diff)**, `plugins/agents-core/skills/execute-plan/SKILL.md:~194` and `plugins/agents-core/hooks/run-guard.sh:490`: the new line "after closeout end on `Run: HANDOFF`" contradicts the Stop hook, which accepts HANDOFF only while `.ctx` exists. A coordinator under 110k is sent back. Fix: accept HANDOFF in `run-guard.sh` when the marker has `meta coordinator on`, or reword the line to end on `Run: DONE`.
2. **Non-blocking (diff)**, `plugins/agents-core/lib/at.py:1693` and `context-budget.md:3`: an armed Codex coordinator also gets 110k. Fix: say in the docs that it applies to any armed coordinator.
3. **Non-blocking (diff)**, `plugins/agents-core/hooks/tests/test-hooks.sh`: nothing asserts the Agent matcher in `hooks.json`. Fix: add a `jq` check near line 1241.

Rulings:
a. Acceptable. The counts follow the generated manifest. The matcher is dead in Codex but harmless.
b. Intended by the code, not by the plan. Keep it and document it.
c. Yes, the refusal can happen, and it contradicts the docs. This is finding 1 and it blocks.
d. Followup. `CHANGELOG.md` has no Unreleased section, so the release step owns the entry. The release note must say the coordinator budget is now on by default.
