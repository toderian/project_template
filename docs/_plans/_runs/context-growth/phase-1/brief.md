# Brief — context-growth · phase 1 of 6: `at context`, a profile of one session

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-1/report.md`

## This phase

Phase 1 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 1: `at context`, a profile of one session

Files: `plugins/agents-core/lib/context_profile.py` (new), `plugins/agents-core/lib/at.py`,
`scripts/tests/test_context_profile.py` (new), `scripts/tests/run-all.sh`.

- [ ] A module, standard library only, that reads one Claude Code transcript (main chain, not sidechains) and
  returns: compactions with trigger, tokens before and after; per segment the first context, the maximum, owner
  prompts, task notifications and API calls; context added per source (tool name, MCP server, agent type,
  prompts and attachments), attributed from the usage of consecutive API calls; Bash output by command word;
  images read; the skills re-attached at the last compaction with their size.
- [ ] Compaction boundaries and per-call usage are read with the existing code in
  `plugins/agents-core/lib/task_usage_compaction.py` and `plugins/agents-core/lib/sup_digest.py` where it fits. The
  report says what was reused and why the rest was not.
- [ ] `at context [--transcript PATH | --session ID] [--segments] [--detail]`. With neither option it takes the
  newest transcript of the current checkout. The default output is at most 25 lines. `--segments` adds one line
  per segment, `--detail` the command and extension tables.
- [ ] It reads a 300 MB transcript with single lines over 1 MB in seconds: lines it does not need are skipped
  before JSON parsing.
- [ ] Tests build a synthetic transcript in a temporary directory and assert the numbers above, the 25-line
  default, the exit 3 case and a line over 1 MB.

The audit script is the starting point. It is outside the repository; the coordinator gives its path in the
dispatch prompt and no committed file names it. If the file is gone, write the module from this phase text.

Checks: `python3 scripts/tests/test_context_profile.py`; `python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A1. `at context` prints, for a Claude Code transcript: compactions by trigger, owner prompts per segment,
  the context right after a compaction, the largest sources of growth with their share, and the re-attached
  skills with any at the 20,000-character cut marked. With no transcript it exits 3 with one line on stderr.
- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.

Rule for every file you write or commit: no downstream repository name, no session id, no transcript text, no
private tool name. This repository is public.

## Orchestrator notes

- Work mode task-branch, autonomy L3, branch `feat/context-growth`, BASE 382ae54.
- Scope fence: `plugins/agents-core/lib/context_profile.py` (new), `plugins/agents-core/lib/at.py`, `scripts/tests/test_context_profile.py` (new), `scripts/tests/run-all.sh`.
- Out of scope: phases 2 to 6, and the dirty or untracked files under `docs/_plans/` that belong to other work.
- Delete: none.
- Size: about 300 added runtime lines, about 200 added test lines.
- Check: `python3 scripts/tests/test_context_profile.py` (~10 s); `python3 scripts/build.py --check` (~5 s).
- Report: docs/_plans/_runs/context-growth/phase-1/report.md
- Risk: risky: transcripts hold private data and lines over 1 MB; output must carry no transcript text beyond tool, command and extension names; existing `at` subcommands must not change.
- Starting point: the audit script (path given in the dispatch prompt), outside the repository. Its command list holds one private tool name that must not be copied into any file.
- Tests use only a synthetic transcript built in a temporary directory. Never copy real transcript lines into a fixture or report.
- One module or question per thread. Write findings to the report as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.

## Report contract

- Write `## Test plan` first in your report, before code: one row per behaviour in this phase's checklist,
  the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line
  reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.
- The report holds the `## Status:` block, files changed, and every check you ran with its result.
- A dispatch prompt naming `Report: <path>`: your reply is the full report, its status block ends with
  that `Report:` line, and the stop hook saves it. A prompt naming `Report path:`: write the report
  there and reply in at most 15 lines, ending with the `## Status:` block.
- Do not commit or stage. Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.
- Do not edit outside the scope fence in the orchestrator notes; report NEEDS_CONTEXT instead.
