# P0 report: evidence

Scripts (scratch, not in repo): `/tmp/claude-1000/s/598096997089/scratchpad/p0.py`, spike dir `/tmp/claude-1000/s/598096997089/scratchpad/p0-spike/` (hook.sh, settings.json).
Source transcript: `/home/vi/.claude/projects/-home-vi-work-vitalii-repos-project-template/dff046c9-d01f-4781-8111-8a88b6a26a3c.jsonl` lines 1-3763. Context study: `/tmp/claude-1000/s/100253352197/scratchpad/context-study.md`.
Method: `<task-notification>` user entries (string content), joined to `Agent` tool_use by `<tool-use-id>` or by agentId from the launch result; resumed = task id seen before. Cap = more than 15 lines or 1,500 characters of `<result>`.

## Notices by type and thread (n, over cap, chars, briefs with a Report: line)
```
execution-worker resumed  n=40 over=29 chars=71114 withReport=12
implementer first         n=11 over=11 chars=43811 withReport=0
researcher first          n=2  over=2  chars=36520 withReport=1
plan-critic first         n=4  over=4  chars=31856 withReport=1
reviewer first            n=11 over=6  chars=28721 withReport=11
execution-worker first    n=13 over=8  chars=26566 withReport=1
general-purpose first     n=5  over=5  chars=18454 withReport=0
implementer resumed       n=9  over=7  chars=17143 withReport=0
claude-code-guide first   n=2  over=2  chars=8566  withReport=0
plan-critic resumed       n=2  over=2  chars=5934  withReport=0
security-auditor first    n=3  over=0  chars=2439  withReport=3
reviewer resumed          n=1  over=0  chars=603   withReport=1
total 103 notices, 76 over, 271,855 of 291,727 chars, max 18,791
```
Agent calls: 56; 50 delivered by notice, 6 without a notice (foreground results). Brief `Report:` form: most briefs of execution-worker, implementer, general-purpose, claude-code-guide and some plan-critic/researcher had no `Report:` line; reviewer and security-auditor briefs had one (5 reviewer briefs used an absolute path). Raw counts from the first pass were inflated by duplicate transcript entries and are not used; the gap table below counts notices.

## Gap classification (notice, over/under cap, chars over)
```
not in matcher / over          7   27,020
role, abs Report path / over   5   19,935
role, no Report line / over   53  177,155
role, no Report line / under  13
role, rel Report path / over  11   47,745
role, rel Report path / under 14
```
Hook facts (`plugins/agents-core/hooks/require-subagent-status.sh`): matcher in `hooks/hooks.json:46` lists 7 role cards only; save happens only for `Report:` paths matching `/docs/tasks_manager/_runs/*.md/` or `/docs/_plans/_runs/*.md/` (relative); the 12-line ask only when `${#MESSAGE}` > 1200 and a save succeeded and `agent_id` is present. Cached plugin 1.26.1 already contains it (session started 2026-12-04).

## Armed
`at run-guard arm --coordinator` at lines 840, 859, 1988, 1992, 2649. Marker `/home/vi/.local/state/agents-template/run-guard/dff046c9-d01f-4781-8111-8a88b6a26a3c`: three `state` lines, `meta coordinator on`, armed 2026-12-06T11:49:45+0200. 10 notices precede line 840.

## Repeated stop text
140 attachments `hookName:Stop`, `stdout:"{}\n"`, command `"${CLAUDE_PLUGIN_ROOT}"/hooks/run-guard.sh`, exit 0 (hooks.json 41-44).

## Spike updatedToolOutput (Claude Code 2.1.337)
Command: `claude -p --model haiku --settings settings.json --permission-mode bypassPermissions --no-session-persistence --disable-slash-commands '<Agent general-purpose, run_in_background false, reply PINEAPPLE; print tool result>' < /dev/null`, hook = PostToolUse matcher `Agent` printing `{"hookSpecificOutput":{"hookEventName":"PostToolUse","updatedToolOutput":...}}` (string, then object). Exit 0, output `PINEAPPLE` (not `REPLACED-BY-HOOK-XYZ`) in both. Hook input had `tool_response` with the original result, so the hook ran; output was ignored for Agent. Default (no flag) call is async: `tool_response.status = async_launched`.

## P4 sources
`plugins/agents-core/lib/context_doctor.py:9,14-24`; `plugins/agents-core/lib/at.py` `_run_guard_context` (~1683); `plugins/agents-core/hooks/context-guard.sh:21-23,50-67`; `plugins/agents-core/hooks/hooks.json:5-22`; `plugins/agents-core/skills/execute-plan/references/context-budget.md:1-12`; `.claude/settings.json` autoCompactWindow 300000; `git config agents.contextBudget` unset. Segment contexts from the context study table.
