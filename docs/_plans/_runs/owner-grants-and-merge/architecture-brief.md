Task description: Review this approved implementation plan before execution.
Plan: docs/_plans/owner-grants-and-merge.md (repo: agents-template, a plugin marketplace of skills, hooks and the `at` CLI for Claude Code and Codex; tests: `bash scripts/tests/run-all.sh`). Decisions D1-D6 are the owner's (see the plan).
Acceptance criteria:
- The plan fits the existing architecture and local patterns (AGENTS.md: bash + python3 stdlib + jq only, generated files via scripts/build.py, hooks never trap a session).
- Phase boundaries are independently committable; the Order section is right about which phases share files.
- Test strategy is sufficient for each phase's checks.
- Each phase's claims about existing code hold: Claude Code's UserPromptSubmit payload carries `.prompt` and lets a hook add context; the Notification hook event and its matchers (`permission_prompt`, `idle_prompt`) exist; build.py can carry a hook event that Codex lacks; run-guard.sh's BLOCKED path and the supervised branch can take a strict check without trapping; the supervisor tick (sup_tick.py TICK_RULES, sup_guard.py allowlist, sup_ask.py escalate) can take levels; block-dangerous-git.sh can fence `gh pr merge` and owner-only `at grant` commands; `!` owner shell commands bypass PreToolUse hooks; the existing peer-stamp patch-id check can be reused by `at pr merge`; how the hub repo is detected (code_repo in state.md, Repos row).
- Risks are identified: an agent forging a grant (store path, shell writes), strict mode sending back a real owner-only stop, hub misdetection merging code PRs without a grant, Codex parity, the supervisor tick getting a merge command.
- Simplicity: anything the plan builds that it does not need, or a smaller shape that meets the owner's rules (stop only on code merge or Owner only items; hub PRs auto-merged; merge grants from the owner only; supervisor levels).
Scope fence: read-only; do not edit files.
Context files: the plan; plugins/agents-core/hooks/run-guard.sh and hooks/lib/run-open.sh; plugins/agents-core/hooks/hooks.json; plugins/agents-core/hooks/block-dangerous-git.sh; plugins/agents-core/hooks/block-write-sensitive.sh; scripts/build.py; plugins/agents-core/lib/at.py (cmd_run_guard, peer stamp use); plugins/agents-core/lib/peer.py; plugins/agents-core/lib/sup_tick.py, sup_ask.py, sup_guard.py, sup.py, sup_state.py; plugins/agents-core/skills/unattended-run/SKILL.md; plugins/agents-core/skills/execute-plan/SKILL.md; plugins/agents-core/skills/git-discipline/references/autonomy-levels.md; plugins/agents-tasks/skills/complete-task/SKILL.md; plugins/agents-core/seed/ (settings); plugins/agents-core/hooks/tests/test-hooks.sh; scripts/tests/test-at.sh.
Model hint: strongest available, highest effort.
Your reply is the review; at most 40 lines ending in:
## Status: DONE | DONE_WITH_CONCERNS | BLOCKED
## Architecture verdict: PROCEED | REVISE | BLOCKED
## Blocking findings: <count>, one line each
## Required plan changes: <one line each>
