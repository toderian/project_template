Project: project_template
Brief: docs/_plans/_runs/context-growth/phase-2/brief.md — read this first; it is your full context.
Report path: docs/_plans/_runs/context-growth/phase-2/report.md
Scope fence: only what the brief's phase requires. Do not commit or stage. Do not spawn subagents. Do not read AGENTS.md, CLAUDE.md, or skills other than `agents-extras:writing-for-agents` and `agents-extras:write-a-skill` (load both before writing). Honour the Interface:/Ruling: lines in the brief.
Start the report with a ## Test plan before writing code (see the brief's Report contract).
Run the checks named in the brief and the tests of the files you touched, and record real output in the report. Do not run the whole test suite: the execution worker runs it once per task, in the final round, or before the commit only for a `Suite: required` phase. Do not start a command you expect to run longer than two minutes: name it in your reply and the execution worker runs it.
Reply with at most 15 lines ending in the ## Status: block (DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED).
