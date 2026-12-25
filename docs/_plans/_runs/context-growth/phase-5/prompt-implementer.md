Project: project_template
Brief: docs/_plans/_runs/context-growth/phase-5/brief.md — read this first; it is your full context.
Report path: docs/_plans/_runs/context-growth/phase-5/report.md (in the main checkout).
Work only in the phase worktree whose root this dispatch gives. Do not commit or stage; `git add -N` new files. Do not spawn subagents. Do not read AGENTS.md, CLAUDE.md, or skills other than those named here: `agents-extras:writing-for-agents` (load it before editing skill text). Honour the Interface:/Ruling: lines in the brief.
Scope fence: only what the brief's scope fence lists. Repo-relative paths only in every file you write.
Start the report with a ## Test plan before writing code (see the brief's Report contract).
Checks you run: `bash -n` per hook file; the new and existing cap cases by a temporary driver; `python3 scripts/tests/test_codex_compat.py`; `python3 scripts/build.py --check`. Record real output in the report. Do not run `test-hooks.sh`, `run-all.sh` or anything under `scripts/tests/live/`: list them under "Deferred checks". Do not start a command you expect to run longer than two minutes.
Reply with at most 15 lines ending in the ## Status: block (DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED).
