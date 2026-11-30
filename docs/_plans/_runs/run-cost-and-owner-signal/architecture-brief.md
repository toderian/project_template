Task description: Review this approved implementation plan before execution.
Plan: docs/_plans/run-cost-and-owner-signal.md (repo: agents-template, a plugin marketplace of skills, hooks and the `at` CLI for Claude Code and Codex; tests: `bash scripts/tests/run-all.sh`). Decisions D1-D4 are taken as recommended (see docs/_plans/_runs/run-cost-and-owner-signal/state.md).
Acceptance criteria:
- The plan fits the existing architecture and local patterns (AGENTS.md: bash + python3 stdlib + jq only, generated files via scripts/build.py, hooks never trap a session).
- Phase boundaries are independently committable; the Order section is right about which phases share files.
- Test strategy is sufficient for each phase's checks.
- Each phase's claims about existing code hold: run-guard.sh accepts BLOCKED with open rows and dedupes notify by text; sup_digest.worker_usage can share a tail reader; the statusLine input carries session_id; SubagentStop input carries last_assistant_message; whether PreToolUse hook input names the calling subagent's type (D2); `at lease run` exists and fits Phase 5.
- Risks are identified: a Stop hook reading large transcripts, a send-back loop with the existing MAX_SENT_BACK, reviewers gaining Write, HANDOFF outside a supervisor colliding with sup_event's context_note rule, Codex parity.
Scope fence: read-only; do not edit files.
Context files: the plan; plugins/agents-core/hooks/run-guard.sh and hooks/lib/run-open.sh; plugins/agents-core/hooks/hooks.json; plugins/agents-core/hooks/require-subagent-status.sh; plugins/agents-core/hooks/block-write-sensitive.sh; plugins/agents-core/lib/at.py (cmd_run_guard, doctor); plugins/agents-core/lib/sup_digest.py (worker_usage); plugins/agents-core/lib/sup_event.py; plugins/agents-core/lib/run_watch.py; plugins/agents-core/lib/lease.py; plugins/agents-core/seed/statusline.sh; plugins/agents-core/agents/reviewer.md; plugins/agents-core/skills/execute-plan/SKILL.md, references/briefs.md, references/run-state.md; plugins/agents-core/skills/ask/SKILL.md; plugins/agents-core/hooks/tests/test-hooks.sh; scripts/tests/test-at.sh.
Model hint: strongest available, highest effort.
Your reply is the review; at most 40 lines ending in:
## Status: DONE | DONE_WITH_CONCERNS | BLOCKED
## Architecture verdict: PROCEED | REVISE | BLOCKED
## Blocking findings: <count>, one line each
## Required plan changes: <one line each>
