# Plan: slower context growth in long sessions

Status: agreed with the owner 2026-12-24 (items 1 to 4 of the audit summary; the owner said to create the task
and execute it). Execution: serial. Phases 2 to 6 edit the same skill and hook files, and phase 1 shares
`scripts/tests/run-all.sh` with phase 3.

Rule for every file this run writes or commits (plan, briefs, reports, reviews, tests, fixtures): no downstream
repository name, no session id, no transcript text, no private tool name. This repository is public.

## Why

An audit on 2026-12-24 read one month of Claude Code session transcripts from the repositories that use this
template. Measured, main thread only:

- After every compaction 64k to 106k tokens are back in context before any work starts (50k to 60k in a fresh
  session). Long sessions compact every 2 to 7 owner prompts, most of them by hand.
- Claude Code re-attaches every invoked skill after a compaction: the first 20,000 characters of each
  (5,000 tokens), 25,000 tokens in total, most recent first. A longer skill ends with
  `[... skill content truncated for compaction; use Read on the skill path if you need the full text]`.
  `agents-core:execute-plan` is 35k characters, so its re-attached copy is cut, and `hooks/run-guard-remind.sh`
  tells the agent to load the skill again: a cut copy plus a full copy, about 19k tokens in every segment of a
  run. `agents-core:unattended-run`, `agents-core:subagent-protocol` and `agents-tasks:knowledge-base` are at
  about 20k characters each.
- The armed coordinator's budget is 110k tokens. A compaction restarts it at 70k to 88k, and one phase costs it
  about 46k. One measured six-phase run was compacted five times, at 87k to 136k.
- Subagent replies that come back whole are 9% to 12% of all context growth, and 39% of the input side in one
  repository. Role agents in armed runs keep to the 15-line cap (1.0k to 1.5k characters). Other sessions and
  agent types return 2k to 20k characters each.
- The template counts compactions for task usage (`plugins/agents-core/lib/task_usage_compaction.py`) and has a
  spend study script (`scripts/study/session_spend.py`), but no command shows where the context of one session
  comes from. The audit used a throwaway script.

## Decisions

- Decision: coordinator budget 170,000. It is the restart base (65k to 90k) plus two phases (about 45k each).
  The owner was asked for a number with 170k recommended and said to go ahead.
- Decision: skill size limit 18,000 characters for the whole `SKILL.md`. The harness cuts at 20,000; the margin
  covers a difference in how it counts.
- Decision: the reply cap is not enforced in sessions that are neither armed nor in dispatch-first mode. There the
  main thread often needs the whole answer, and a second stop costs the subagent one more call.
- Out of scope: a line printed after each compaction, a meter for main-thread reads, the screenshot rule, the
  delegation step in `agents-tasks:cross-repo-pr-review`, the 150,000 default of other armed runs, a release.

## Acceptance criteria

- [x] A1. `at context` prints, for a Claude Code transcript: compactions by trigger, owner prompts per segment,
  the context right after a compaction, the largest sources of growth with their share, and the re-attached
  skills with any at the 20,000-character cut marked. With no transcript it exits 3 with one line on stderr.
- [x] A2. No `SKILL.md` under `plugins/` is over 18,000 characters, and a check that `bash scripts/tests/run-all.sh`
  runs fails when one is.
- [x] A3. After a compaction the run-guard reminder does not tell the agent to load `agents-core:execute-plan`
  while its text is in context.
- [x] A4. A coordinator-armed Claude run is past its budget at 170,000 tokens, not at 110,000, and every skill,
  reference, hook comment, test and seed line that names the number says the same.
- [x] A5. In an armed session and in a dispatch-first session, a subagent reply over the cap from any agent type
  is saved whole and the subagent is asked once for the short form ending `Saved: <path>`. A reply still over the
  cap on its second stop is saved whole before it passes. Sessions that are neither armed nor dispatch-first are
  handled as today.
- [x] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [x] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.

## Prerequisite: the seed line count

Files: `plugins/agents-core/seed/AGENTS.md` and what `scripts/build.py` regenerates from it.

The `test-at.sh` case "migrated AGENTS.md is 205 lines (> 200)" fails on clean `382ae54` (seed 198 lines + 7 from the
local migration test; CI skips the case). The pre-commit gate fails on the base revision, so no phase can be
committed.

- [ ] The seed is 193 lines or fewer; no rule, command, path, table row or heading is removed;
  `bash scripts/tests/run-all.sh` passes.

Checks: `bash scripts/tests/run-all.sh`.

## Phase 1: `at context`, a profile of one session

Files: `plugins/agents-core/lib/context_profile.py` (new), `plugins/agents-core/lib/at.py`,
`scripts/tests/test_context_profile.py` (new), `scripts/tests/run-all.sh`.

- [x] A module, standard library only, that reads one Claude Code transcript (main chain, not sidechains) and
  returns: compactions with trigger, tokens before and after; per segment the first context, the maximum, owner
  prompts, task notifications and API calls; context added per source (tool name, MCP server, agent type,
  prompts and attachments), attributed from the usage of consecutive API calls; Bash output by command word;
  images read; the skills re-attached at the last compaction with their size.
- [x] Compaction boundaries and per-call usage are read with the existing code in
  `plugins/agents-core/lib/task_usage_compaction.py` and `plugins/agents-core/lib/sup_digest.py` where it fits. The
  report says what was reused and why the rest was not.
- [x] `at context [--transcript PATH | --session ID] [--segments] [--detail]`. With neither option it takes the
  newest transcript of the current checkout. The default output is at most 25 lines. `--segments` adds one line
  per segment, `--detail` the command and extension tables.
- [x] It reads a 300 MB transcript with single lines over 1 MB in seconds: lines it does not need are skipped
  before JSON parsing.
- [x] Tests build a synthetic transcript in a temporary directory and assert the numbers above, the 25-line
  default, the exit 3 case and a line over 1 MB.

The audit script is the starting point. It is outside the repository; the coordinator gives its path in the
dispatch prompt and no committed file names it. If the file is gone, write the module from this phase text.

Checks: `python3 scripts/tests/test_context_profile.py`; `python3 scripts/build.py --check`.

## Phase 2: `agents-core:execute-plan` fits the re-attach limit and is loaded once

Files: `plugins/agents-core/skills/execute-plan/SKILL.md`, `plugins/agents-core/skills/execute-plan/references/`,
`plugins/agents-core/hooks/run-guard-remind.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`, and any file
whose cross-reference to an execute-plan step moved.

- [x] `SKILL.md` is at most 18,000 characters (`wc -m`). It keeps: the purpose and who does what; the required
  outcome; the stop forms (`Run:` lines) and the rule for owner questions; one entry per step 0 to 8; the sub-step
  list of step 5 with each sub-step's command and its done test; Limits and the quality bar. The text outside steps
  0 to 4 and 6 to 8 is about 18,000 characters today, so it is cut too: the detail of the step 5 sub-steps (the
  gate fan-out, the fix loop and the structural-round rule, adjudication at the cap, verification and scheduling,
  re-validation and re-baselining) moves to a new `references/phase-loop.md`, and the long rules of "Run to the
  end" move to a reference of their own. Steps 0 to 4, 6, 7 and 8 move to references the same way. Each moved block
  leaves an entry in `SKILL.md`: what the step is for, the reference to read, and how to tell it is done.
- [x] `SKILL.md` says once: read a step's reference when the step starts, and read it again after a compaction
  while the run is still in that step. Only `SKILL.md` comes back after a compaction; a reference does not.
- [x] Step numbers and section headings stay, so `step 5.6`, `step 7` and every `§"..."` reference from another
  file still resolve. Check with a search for `execute-plan` across `plugins/`. The sub-step numbers of step 5
  (5.1 to 5.12) stay too.
- [x] No rule is lost. The report lists every block that left `SKILL.md` as `block → file §section`, and every
  deletion as `deleted: duplicate of <where>`.
- [x] `run-guard-remind.sh` is right for both harnesses, because Codex runs the same hook. It names
  `agents-core:execute-plan` literally (`scripts/tests/live/e2-compaction.sh` searches for it), tells the agent to
  resume from `state.md`, to load the skill only when its text is not in context or ends with a truncation marker,
  and to read again the reference of the step the first open row is in. It makes no claim about what a harness
  re-attaches.
- [x] Prose follows `agents-extras:writing-for-agents`; mechanics follow `agents-extras:write-a-skill`.

Checks: `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` (at most 18,000);
`python3 scripts/tests/test_codex_compat.py`; `bash plugins/agents-core/hooks/tests/test-hooks.sh`;
`python3 scripts/build.py --check`.

## Phase 3: a size limit for every skill

Files: `AGENTS.md`, `scripts/tests/test_codex_compat.py` (it holds the skill rules today), and every `SKILL.md`
over the limit with its `references/`.

- [x] `scripts/tests/test_codex_compat.py` fails, naming the file and its size, when a `SKILL.md` under `plugins/`
  is over 18,000 characters. A case in the test proves it with an oversize skill written to a temporary directory.
- [x] `AGENTS.md` §"Writing skills" states the limit and the reason in one bullet.
- [x] `agents-core:unattended-run`, `agents-core:subagent-protocol`, `agents-tasks:knowledge-base` and any other
  skill over the limit are brought under it the same way as phase 2: material moves to `references/`, section
  headings that other files point at stay, and the report lists each move and deletion.

Checks: `python3 scripts/tests/test_codex_compat.py`; `python3 scripts/build.py --check`.

## Phase 4: coordinator budget 170,000

Files: `plugins/agents-core/lib/context_doctor.py`, its tests, and every file that states the old number.

- [x] `COORDINATOR_BUDGET = 170000`, with a comment that gives the reason from "Decisions".
- [x] Every place that says 110k, 110,000 or 110000 for the coordinator says 170k: skills, references, hook
  comments, tests, the seed. `git config agents.contextBudget` still overrides it.
- [x] A test shows a coordinator marker under budget at 169,999 and over it at 170,001.
- [x] The transcript fixture in `plugins/agents-core/hooks/tests/test-hooks.sh` that stands for a session past the
  coordinator budget (120,000 tokens today) is raised above 170,000 in every case that uses it, and a case below
  170,000 shows no refusal, so every case still tests the limit.

Checks: the tests that cover `guard_budget` and `at run-guard context`; `python3 scripts/build.py --check`.

## Phase 5: the reply cap holds for every agent type

Files: `plugins/agents-core/hooks/require-subagent-status.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`,
`plugins/agents-core/skills/subagent-protocol/`, `plugins/agents-core/skills/dispatch-first/SKILL.md`,
`plugins/agents-core/hooks/dispatch-mode.sh`, `plugins/agents-core/hooks/lib/`.

First establish from the hook which condition lets a long reply through today (agent type, no armed run, no
`Report:` path) and state it in the report.

- [x] The cap and the short form stay as `agents-core:subagent-protocol` defines them.
- [x] In a session with an armed run that is not done, and in a session where dispatch-first mode is on (the test
  `hooks/dispatch-mode.sh` uses), a reply over the cap from any agent type is saved whole and the subagent is
  asked once for the short form ending `Saved: <path>`. An agent type without the `## Status:` contract is not
  asked for a status line.
- [x] The second stop always passes. A session that is neither armed nor in dispatch-first mode, a reply under the
  cap, and a harness that sends no agent id are handled as today.
- [x] `agents-core:subagent-protocol` and `agents-core:dispatch-first` say where the cap applies, in one place
  each.
- [x] The test for dispatch-first mode is one helper under `hooks/lib/`, used by `dispatch-mode.sh` and
  `require-subagent-status.sh`. `dispatch-mode.sh` exits early on any input that carries an agent id, so its own
  test cannot be called as it is.
- [x] In a dispatch-first session with no armed run the whole reply is saved in the directory
  `agents-core:dispatch-first` already uses for thread files, or, if it has none, in the session's guard directory.
  If the save fails the reply passes whole: a reply is never lost.
- [x] A reply that is still over the cap on its second stop is saved whole before it passes, with or without a
  status line.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/build.py --check`.

## Phase 6: changelog and README

Files: `CHANGELOG.md`, `README.md`.

- [x] `CHANGELOG.md` has the five changes under the unreleased heading, each with what changes for a downstream
  repository.
- [x] `README.md` lists `at context` where it lists the other `at` commands.

Checks: `python3 scripts/build.py --check`.

## Execution log

- 2026-12-24: base `382ae54`, branch `feat/context-growth`; run opened in `docs/_plans/_runs/context-growth/`; phase 1 baseline `python3 scripts/build.py --check` passed (`build: ok`, exit 0).
- 2026-12-24: architecture review: REVISE, 10 changes, 4 blocking (`_runs/context-growth/architecture-review.md`); all 10 applied to the plan; reconciled by the coordinator without a second review.
- 2026-12-25: prerequisite seed repair committed as `4286443`; lease timing case repaired as `3791a36`.
- 2026-12-25: phase 1: `at context` added (`plugins/agents-core/lib/context_profile.py`, verb in `at.py`, tests, `run-all.sh` step, coordinator verb list). Spec PASS, quality PASS, security PASS after fix 1 and fix 2; Medium items in `_runs/context-growth/phase-1/followups.md`.
  - size: Total: +474 / −1, 4 files. Code net +299 (3 files). Test net +174 (1 files). Docs net +0 (0 files). Fixture net +0 (0 files). Flagged: none
  - fix 1 size: Total: +88 / −27, 2 files. Code net +24 (1 file). Test net +37 (1 file). Docs net +0. Fixture net +0. Flagged: context_profile.py +24 — a fix round grew the module; the reason claimed in report.md is a quoted-word reader replacing `PREAMBLE` (item 4) and block weighing for images (items 5, 6).
- 2026-12-25: phase 2: `agents-core:execute-plan` cut from 35,119 to 12,164 characters, step detail moved to four references, run-guard reminder loads the skill only when its text is missing (16,969 characters after the fix rounds). Spec PASS, quality PASS, security PASS after fix 1 and fix 2. Size (fix 2): Total: +27 / −27, 5 files. Code net +0 (1 file). Test net +0 (0 files). Skill and reference text net +0 (4 files). Fixture net +0.
- 2026-12-25: phase 3: every `SKILL.md` limited to 18,000 characters, checked by `scripts/tests/test_codex_compat.py`; `agents-core:unattended-run`, `agents-core:subagent-protocol` and `agents-tasks:knowledge-base` brought under it by moving text to references. Spec PASS, quality PASS after fix 1. Size: Total: +310 / −184, 13 files. Code net +0 (0 files). Test net +19 (1 files). Skill and reference text net +105 (11 files). Docs net +2 (1 files). Fixture net +0 (0 files).
- 2026-12-25: phase 4: review FAIL (2 Critical, 2 Minor), fix 1 closed by the hook test run and a mechanical check; `Total: +24 / −19, 6 files` (`_runs/context-growth/phase-4/size-fix-1.md`).
- 2026-12-25: phase 5: spec, quality and security PASS; fix round 1 re-reviewed PASS; `Total: +41 / −7, 5 files` for the fix (`_runs/context-growth/phase-5/size-fix-1.md`).
- 2026-12-25: phase 6: review PASS, fix 1 checked mechanically; `Total: +20 / −0, 2 files` (`_runs/context-growth/phase-6/size.md`).
- 2026-12-25: final round: final review 1 PASS, security seat PASS, validator PASS, final review 2 FAIL with 1 Critical and 3 Minor. Final repair 1 (R1 linked-worktree reply loss, R2 hub PR rule, R3 wording and restart figures) re-reviewed PASS. Findings 3 and 4 of final review 2 filed as follow-ups (`_runs/context-growth/final/followups.md`). A7 search: 134 names and 3 patterns, no real hit in the committed content (`_runs/context-growth/final/a7-check.md`). The closeout commit runs the full test suite as its pre-commit gate.
