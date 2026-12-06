P3 is done. `bash scripts/tests/run-all.sh` passes (rc 0), and `test-hooks.sh` reports 1197 passed, 0 failed. I wrote no report file, so this reply is the report.

Worktree: `/home/vi/work/vitalii/repos/project_template/.claude/worktrees/p3`. Nothing is staged or committed.

- **Hook:** `require-subagent-status.sh` now caps every agent type in a session with an armed run guard (15 lines or 1.5k characters).
  - A reply over the cap is saved to `<last armed run dir>/replies/<agent-id>-<n>.md`, and the subagent is refused once and asked for 15 lines ending `Saved: <path>`.
  - A second long reply passes with a `warning:` line on stderr.
  - The `## Status:` rule still applies only to the role cards (bare or `agents-core:`-prefixed) and an unknown type, as before.
- **Matcher:** `hooks.json` SubagentStop matcher is now `*`. `build.py` regenerated `hooks.codex.json` and the implementer and reviewer Codex `.toml` files.
- **Cap definition:** the cap is defined once in `agents-core:subagent-protocol`. `implementer.md`, `reviewer.md` and `briefs.md` point at it, and `briefs.md` asks for a pointer to the plan by path and heading.
- **Tests:** one contiguous "cap" block in `test-hooks.sh`, 10 checks.
- **Existing tests changed:**
  - In `test-hooks.sh`, the roles-in-matcher check became a check that the matcher is `*`.
  - One symlink case now expects exit 2, because an armed session's refused `Report:` path now falls through to the cap.
  - In `scripts/tests/test_sup_flow.py`, line 301 now selects the `*` entry.

Files changed:
- `plugins/agents-core/hooks/require-subagent-status.sh`
- `plugins/agents-core/hooks/hooks.json`
- `plugins/agents-core/hooks/hooks.codex.json`
- `plugins/agents-core/hooks/tests/test-hooks.sh`
- `plugins/agents-core/agents/implementer.md`
- `plugins/agents-core/agents/reviewer.md`
- `plugins/agents-core/codex/agents/implementer.toml`
- `plugins/agents-core/codex/agents/reviewer.toml`
- `plugins/agents-core/skills/subagent-protocol/SKILL.md`
- `plugins/agents-core/skills/execute-plan/references/briefs.md`
- `scripts/tests/test_sup_flow.py`

Concerns:
- `scripts/tests/test_sup_flow.py` is outside the brief's named files. It broke on the `*` matcher and I fixed it, so please check that change in the port.
- Where the marker names several runs, the last armed run wins.
- Replies land in the tracked `_runs/` tree.
- The cap applies only when the input carries `agent_id`, so Codex without an id is unchanged.
- The existing 12-line ask after a saved `Report:` still applies, including in unarmed sessions.

Not checked: a live Claude Code subagent run. The `*` matcher is proven only by hook-level tests and the generated JSON, not by a real dispatch.

## Status: DONE

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-3/report.md (not written; this reply is the record)
