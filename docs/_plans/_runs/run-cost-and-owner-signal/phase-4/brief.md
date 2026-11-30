# Phase 4 brief: reports saved by the hook, never retyped

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan: docs/_plans/run-cost-and-owner-signal.md.
Read the plan's "Constraints" section and "### Phase 4" section in full (it was revised during execution: no Write tool for reviewers; the SubagentStop hook saves the reply). Decision D5 in state.md supersedes D2.

## This phase

Checklist (plan Phase 4 steps 1-4 and Checks):
- [ ] Step 1: agent files (reviewer.md, plan-critic.md, security-auditor.md, implementer.md): one rule, ≤ 3 lines each: when the brief names `Report: <path>`, end the reply's status block with a `Report: <path>` line; the reply is still the full report. Then `python3 scripts/build.py` regenerates codex/agents/*.toml (and the seed copies).
- [ ] Step 2: require-subagent-status.sh: after the status check passes, if `last_assistant_message` has a `Report: <path>` line and the path is relative, ends `.md`, has no `..` component, starts with `docs/tasks_manager/_runs/` or `docs/_plans/_runs/`, and its directory exists under the hook's cwd (repo) → write the whole message to it. Anything else: skip silently, fail open. Missing `last_assistant_message`: fail open. ≤ 25 added lines.
- [ ] Step 3: execute-plan SKILL.md step 5.4/5.6 (and step 6 where reports are mentioned): the hook saves the reply to its file; the orchestrator checks the file exists, keeps the verdict block, opens the file only to adjudicate or write findings-R.md; when missing, save a background agent's reply from its output file with the jq line in references/runtime-claude.md, never by retyping. Peer runs point at their --out file. Add the jq line to runtime-claude.md:
  `jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text' <output_file> | awk '/^## Status:/{b=""} {b=b $0 "\n"} END{printf "%s",b}' > <path>` — note the awk keeps the last assistant text block starting at the `## Status:` line; a report whose status block is at the end needs the last message instead: prefer a jq that takes only the last assistant message's text (verify on a real output file under /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/tasks/*.output).
- [ ] Step 4: briefs.md: every review and implementer brief names `Report: <phase-N/...md>`; briefs.md must not grow (shrink or equal).
- [ ] subagent-protocol SKILL.md: one line on the `Report:` rule (point, do not describe twice).
- [ ] Tests (test-hooks.sh): written byte for byte for a `docs/_plans/_runs/x/phase-1/review.md` path; skipped for absolute, `..`, non-.md, outside _runs/, missing dir — stop still passes; no status block → sent back as today, nothing written; no `Report:` → nothing written. test-at.sh `task run` tests unchanged and green; `build.py --check` ok.

Shape: hook ≤ +25 lines; each agent file ≤ +3; briefs.md ≤ current size.

## Orchestrator notes

- Work mode default-branch, autonomy L1. BASE: state.md `Phase 4: BASE` line.
- Scope fence: plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/agents/{reviewer,plan-critic,security-auditor,implementer}.md, plugins/agents-core/codex/agents/*.toml and seed copies (generated only), plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/{briefs.md,runtime-claude.md}, plugins/agents-core/skills/subagent-protocol/SKILL.md, plugins/agents-core/hooks/tests/test-hooks.sh.
- SubagentStop input carries last_assistant_message, agent_type, cwd, stop_hook_active. Writing must use the message bytes exactly (jq -j, no added newline beyond what the message has — decide and test).
- Skill text must stay harness-neutral: no slash-command ids like `/agents-core:x` (test_codex_compat.py checks this).
- `task_run.py` stays unchanged (`at task run` names no Report:).
- Run test-hooks.sh, test-at.sh, `python3 scripts/build.py --check`, python3 scripts/tests/test_codex_compat.py. Not the full suite. Do not commit.
- Reply: your report (## Test plan first, changes with line counts vs Shape, then the `## Status:` block). Under 35 lines.
