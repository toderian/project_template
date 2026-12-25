# Brief — context-growth · phase 6 of 6: changelog and README

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-6/report.md`

## Goal

Tell downstream repositories what the five changes of this task do for them.

## This phase

Phase 6 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 6: changelog and README

Files: `CHANGELOG.md`, `README.md`.

- [ ] `CHANGELOG.md` has the five changes under the unreleased heading, each with what changes for a downstream
  repository.
- [ ] `README.md` lists `at context` where it lists the other `at` commands.

Checks: `python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.

Rule for every file this run writes or commits (plan, briefs, reports, reviews, tests, fixtures): no downstream
repository name, no session id, no transcript text, no private tool name. This repository is public.

## Scope fence

May edit:

1. `CHANGELOG.md`
2. `README.md`

Must not touch: everything else. No version number is edited by hand, no `plugin.json` changes, no `scripts/release.sh`, no tag: this phase makes no release.

## Facts

- `CHANGELOG.md`: `## Unreleased` is line 5 and already holds two entries (lines 7-13: "No half-finished feature", "No question about a pull request"). Keep them. Add the five entries under the same heading, above `## 1.38.0` (line 15), in the style of the existing ones: a bold short name, then what changes for a downstream repository. Line 330 mentions the old 110k budget: history, leave it.
- `README.md`: the `at` command block is in §"Use it in a repo" (heading at line 77; `at doctor` lines 82-90; `grep -n "^at " README.md`). Add one `at context` line there with a short comment in the same column style, next to the `at doctor` lines.
- Read the reports and diffs of phases 1 to 5 (`docs/_plans/_runs/context-growth/phase-N/report.md` in the main checkout) and write what was built. Where a report differs from the plan, follow the report and list the difference in yours.

## What the CHANGELOG must say (from the plan)

1. `at context [--transcript PATH | --session ID] [--segments] [--detail]`: what filled the context of one Claude Code session: compactions by trigger, owner prompts per segment, context after a compaction, largest sources of growth with their share, re-attached skills with those at the 20,000-character cut marked. Default: newest transcript of the checkout; no transcript exits 3. Downstream: a new command, nothing to configure.
2. `agents-core:execute-plan` fits the re-attach limit: `SKILL.md` at most 18,000 characters, step detail in references read when the step starts and again after a compaction; the run-guard reminder asks to load the skill only when its text is missing or cut. Downstream: step numbers unchanged; update the plugin and restart.
3. Size limit of 18,000 characters for every `SKILL.md`, checked by the test suite; `agents-core:unattended-run`, `agents-core:subagent-protocol`, `agents-tasks:knowledge-base` moved text to references. Downstream: the same rules, less context used per re-attach; the check covers skills in this marketplace only.
4. Armed Claude coordinator budget 170,000 tokens (was 110k). Downstream: longer segments before `Run: HANDOFF`; `git config agents.contextBudget` still overrides; Codex keeps its rule.
5. Reply cap for every agent type in armed and dispatch-first sessions: saved whole, asked once for the short form ending `Saved: <path>`; a second long reply is saved before it passes. Other sessions as before. Downstream: dispatch-first sessions get short replies, with the full text under the path given.

Check each claim against the code before writing it (for 1: `grep -n "p_context" plugins/agents-core/lib/at.py` and `plugins/agents-core/lib/context_profile.py`).

## Checks

Run yourself:

- `python3 scripts/build.py --check`
- `python3 scripts/tests/test_codex_compat.py` (it checks that user docs show full skill ids)

Deferred checks (list, do not run):

- `bash scripts/tests/run-all.sh`

## Working rules

- Work only in the phase worktree whose root the dispatch message gives. Do not commit and do not stage; `git add -N` new files.
- BASE is the HEAD of that worktree at dispatch. It is expected to hold phase 1 and the earlier phases; run `git log --oneline -8` and report if it does not.
- Write the report to `docs/_plans/_runs/context-growth/phase-6/report.md` in the main checkout (the dispatch message gives its root), not in the phase worktree. That file is your only write outside the worktree.
- Repo-relative paths only in every file you write: never an absolute worktree path, a system temporary path, a session id or the name of another repository. The repository is public (rule A7 of the plan).
- Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.
- Do not edit outside the scope fence; report NEEDS_CONTEXT instead.
- One module or question per thread. Write findings to the report as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.

Delete: none.
Size: about 20 lines of CHANGELOG and 1 line of README.
Risk: low.

## Report contract

- Write `## Test plan` first in your report, before code: one row per behaviour in this phase's checklist, the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.
- The report holds the `## Status:` block, files changed, every check you ran with its result, and a `## Deferred checks` list with the exact commands.
- A prompt naming `Report path:`: write the report there and reply in at most 15 lines, ending with the `## Status:` block (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`).

## Open

- The plan names five changes but no list; the five above are phases 1 to 5. The seed line join of the prerequisite changes no rule and gets no entry.
- `scripts/tests/test_context_profile.py` is not listed in `.github/workflows/check.yml` (phase 1 follow-up, outside this fence). Do not edit it.
