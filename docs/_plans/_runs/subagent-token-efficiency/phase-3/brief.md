# Brief: phase 3 (P3)

Plan: docs/_plans/subagent-token-efficiency.md. Work only in your lane worktree; commit nothing until the checks pass, then commit once. Never `git commit -a` (add the named paths, then commit), never push.

## Phase P3 — Context budget, wave cap, resume (text)

Shape: at most +12 lines across the fenced files.

P1 and P2 already edited `dispatch-first/SKILL.md` (rule 1 now says a wait or recurring check is a job; the "Pick the role" paragraph routes shell work to `agents-core:execution-worker`). Keep both edits intact. Where a line names a card, name `agents-core:execution-worker`.

Items:

1. Brief line, verbatim, added to each brief template (dispatch-first, the `subagent-protocol` dispatch format, `execute-plan/references/briefs.md`):
   "One module or question per thread. Write findings to the result file as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path."
   Use the existing `## Status: DONE_WITH_CONCERNS` status, so `require-subagent-status.sh` still accepts it.
2. `dispatch-first` rule 2: at most 3 heavy threads at once (a heavy thread edits code or reads more than a few files); queue the rest.
3. `dispatch-first` §Managing threads: resume a failed thread (usage limit, error) with SendMessage from its saved findings; do not re-dispatch it.
4. From the P1 review: in `context-budget.md`'s recurring-check bullet, add a few words saying exit 1 means the check failed and exit 0 means the output changed.

## Done when

- Every brief template (the three above) carries the brief line from item 1, with `## Status: DONE_WITH_CONCERNS` plus the saved path.
- `dispatch-first` caps heavy parallel threads at 3 and says to resume a failed thread with SendMessage.
- `context-budget.md` recurring-check bullet states exit 1 = check failed, exit 0 = output changed.
- Total added lines across the fenced files at most 12 (`git diff --stat`).
- P1 and P2 edits in `dispatch-first/SKILL.md` unchanged.

## Scope fence

Edit only:
- plugins/agents-core/skills/dispatch-first/SKILL.md
- plugins/agents-core/skills/subagent-protocol/SKILL.md (holds the dispatch format)
- plugins/agents-core/skills/execute-plan/references/briefs.md
- plugins/agents-core/skills/execute-plan/references/context-budget.md

Anything else: stop and report NEEDS_CONTEXT. Do not touch `state.md` in the run dir.

## Checks

Run in the lane worktree: `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh`.

## Commit

`docs: cap heavy threads and save progress past the context budget`, with `What changed:` / `Why:` / `Checks:` sections.

## Report contract

Reply with:
- `## Status: DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED`
- files changed and added-line count
- checks run, each with command, exit status and result
- commit hash
