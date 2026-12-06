## Status: DONE
## Verdict: PASS
## Findings: 0 blocking, 1 non-blocking

- `scripts/tests/test-codex-live.sh:100` `== 2` and `:107` `== 16` match `hooks.codex.json`. PreToolUse has 2 groups (Bash, Write|Edit|apply_patch). The 16 commands are Pre 6, Post 3, SessionStart 3, UserPromptSubmit 2, Stop 1 and SubagentStop 1. The other asserted counts (PostToolUse 2, SessionStart 3 groups, Stop 1, SubagentStop 1, no Notification) still hold.
- Fix 1 dropped only the `Agent` matcher group, which held one `context-guard.sh pre` command. `scripts/build.py:82-83` filters it because Codex has no Agent tool. The new filter also drops any group left with no hooks, which is harmless here.
- Other differences from `hooks.json` come from the existing `claude_only` filter at `scripts/build.py:79`. They are `coordinator-tools.sh`, `dispatch-mode.sh tool` and the Notification group. Fix 1 did not cause them. Every Codex-relevant hook is still present: the Bash and write guards, context-guard pre/post, `sup-note`, `session-drift`, `run-guard-remind`, `dispatch-mode` session/prompt, `owner-grant`, `run-guard codex` and `require-subagent-status`.
- Non-blocking: the test-file edit is not in `phase-3/diff.patch`, so the package is incomplete. Add a note to the phase report. The phase is not done without updating that test, because the count assertions would fail.

Report: `docs/_plans/_runs/template-run-friction/phase-3/review.md`