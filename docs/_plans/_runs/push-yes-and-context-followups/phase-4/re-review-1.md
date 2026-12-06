Verdict: PASS
1. Closed. The Stop hook (`run-guard.sh:490`) takes `Run: HANDOFF` only while `.ctx` exists, which means the budget was reached. A supervisor handoff is the other path. `SKILL.md:178-180` now ends a finished plan normally and calls `Run: HANDOFF` "for a reached budget only". Every other HANDOFF mention in `context-budget.md` and `run-state.md` is tied to a passed budget, so nothing tells an under-budget coordinator to end on HANDOFF.
2. Closed. `context-budget.md:3` now says "(Codex included)" and a budget of about 110k.
3. Closed. The `jq` assertion selects the `PreToolUse` entry with `matcher == "Agent"` and checks that its command contains `context-guard.sh pre`. `hooks.json:12-13` has that entry, so the check passes today. It returns "no" if the matcher is dropped or points at another command. `HOOKS_DIR` is defined at `test-hooks.sh:27`.
4. No new finding. The fix is +5 -3 across 3 files, inside the `Shape:` ceilings (docs net +3 against ≤ +6).

I did not run the tests. This review is read-only, from the diff and the files.

## Status: DONE
## Summary: PASS. All three first-round findings are closed, with no regression from the fix.
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)
Report: docs/_plans/_runs/push-yes-and-context-followups/phase-4/re-review-1.md (I can't write files, so this reply is the report.)
