Verdict: FAIL

Spec: every P4 "Done when" item is met except one. The diff does not keep the plan's rule that Codex sessions keep the current budget (finding 2).
Quality: the guard logic is sound. With no transcript it exits 0 when no `.ctx` exists, and a stale `.ctx` still refuses. I did not run the tests.

Findings:
1. **Blocking (diff)**, `plugins/agents-core/skills/execute-plan/SKILL.md:~194` and `plugins/agents-core/hooks/run-guard.sh:490`: the new line "after closeout end on `Run: HANDOFF`" contradicts the Stop hook, which accepts HANDOFF only while `.ctx` exists. A coordinator under 110k is sent back. Fix: accept HANDOFF in `run-guard.sh` when the marker has `meta coordinator on`, or reword the line to end on `Run: DONE`.
2. **Non-blocking (diff)**, `plugins/agents-core/lib/at.py:1693` and `context-budget.md:3`: an armed Codex coordinator also gets 110k. Fix: say in the docs that it applies to any armed coordinator.
3. **Non-blocking (diff)**, `plugins/agents-core/hooks/tests/test-hooks.sh`: nothing asserts the Agent matcher in `hooks.json`. Fix: add a `jq` check near line 1241.

Rulings:
a. Acceptable. The counts follow the generated manifest. The matcher is dead in Codex but harmless.
b. Intended by the code, not by the plan. Keep it and document it.
c. Yes, the refusal can happen, and it contradicts the docs. This is finding 1 and it blocks.
d. Followup. `CHANGELOG.md` has no Unreleased section, so the release step owns the entry. The release note must say the coordinator budget is now on by default.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:1 I:0 M:2)
## Summary: P4 meets its "Done when" items, but the "end on HANDOFF" text contradicts the Stop hook.
Report: docs/_plans/_runs/push-yes-and-context-followups/phase-4/review.md