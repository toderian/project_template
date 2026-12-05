# Brief: phase 2 (P2)

Plan: docs/_plans/subagent-token-efficiency.md. Work only in your lane worktree; commit nothing (the coordinator commits). Never `git commit -a`, never push.

## Phase P2 — Route shell work to `execution-worker`

Shape: two text edits, generated files only from `build.py`; no new files.

- `dispatch-first/SKILL.md` "Pick the role" paragraph: `agents-core:execution-worker` replaces the
  harness's general-purpose agent for a diagnosis, test run or other shell work; general-purpose stays only
  for work that needs web or MCP tools.
- `agents/execution-worker.md` description: add "or run a dispatched diagnosis, test run or shell task".
- `python3 scripts/build.py`; `python3 -m unittest scripts.tests.test_task_run`; probe dispatch for the
  first-call size.

## Done when

- `dispatch-first` routes shell work that fits no other card to `agents-core:execution-worker`; its card description gains one clause for that; `build.py --check` and `run-all.sh` pass.
- A probe dispatch of `execution-worker` on a card-less shell task has a first call at most 18k tokens (done by the coordinator, not the implementer).

## Probe

The probe dispatch (first-call size <= 18k tokens) is done by the coordinator, not you. Do not dispatch it.

## Scope fence

Edit only:
- plugins/agents-core/skills/dispatch-first/SKILL.md
- plugins/agents-core/agents/execution-worker.md
- files `python3 scripts/build.py` regenerates (plugins/agents-core/codex/agents/*.toml and the seed copies)

Anything else: stop and report NEEDS_CONTEXT.

## Checks

Run in the lane worktree: `python3 scripts/build.py` first, then `python3 scripts/build.py --check`, `python3 -m unittest scripts.tests.test_task_run` and `bash scripts/tests/run-all.sh`.

## Report contract

Reply with:
- `## Status: DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED`
- files changed
- checks run, each with command, exit status and result
