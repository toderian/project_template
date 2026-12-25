# Brief — context-growth · phase 2 of 6: `agents-core:execute-plan` fits the re-attach limit and is loaded once

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-2/report.md`

## This phase

Phase 2 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 2: `agents-core:execute-plan` fits the re-attach limit and is loaded once

Files: `plugins/agents-core/skills/execute-plan/SKILL.md`, `plugins/agents-core/skills/execute-plan/references/`,
`plugins/agents-core/hooks/run-guard-remind.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`, and any file
whose cross-reference to an execute-plan step moved.

- [ ] `SKILL.md` is at most 18,000 characters (`wc -m`). It keeps: the purpose and who does what; the required
  outcome; the stop forms (`Run:` lines) and the rule for owner questions; one entry per step 0 to 8; the sub-step
  list of step 5 with each sub-step's command and its done test; Limits and the quality bar. The text outside steps
  0 to 4 and 6 to 8 is about 18,000 characters today, so it is cut too: the detail of the step 5 sub-steps (the
  gate fan-out, the fix loop and the structural-round rule, adjudication at the cap, verification and scheduling,
  re-validation and re-baselining) moves to a new `references/phase-loop.md`, and the long rules of "Run to the
  end" move to a reference of their own. Steps 0 to 4, 6, 7 and 8 move to references the same way. Each moved block
  leaves an entry in `SKILL.md`: what the step is for, the reference to read, and how to tell it is done.
- [ ] `SKILL.md` says once: read a step's reference when the step starts, and read it again after a compaction
  while the run is still in that step. Only `SKILL.md` comes back after a compaction; a reference does not.
- [ ] Step numbers and section headings stay, so `step 5.6`, `step 7` and every `§"..."` reference from another
  file still resolve. Check with a search for `execute-plan` across `plugins/`. The sub-step numbers of step 5
  (5.1 to 5.12) stay too.
- [ ] No rule is lost. The report lists every block that left `SKILL.md` as `block → file §section`, and every
  deletion as `deleted: duplicate of <where>`.
- [ ] `run-guard-remind.sh` is right for both harnesses, because Codex runs the same hook. It names
  `agents-core:execute-plan` literally (`scripts/tests/live/e2-compaction.sh` searches for it), tells the agent to
  resume from `state.md`, to load the skill only when its text is not in context or ends with a truncation marker,
  and to read again the reference of the step the first open row is in. It makes no claim about what a harness
  re-attaches.
- [ ] Prose follows `agents-extras:writing-for-agents`; mechanics follow `agents-extras:write-a-skill`.

Checks: `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` (at most 18,000);
`python3 scripts/tests/test_codex_compat.py`; `bash plugins/agents-core/hooks/tests/test-hooks.sh`;
`python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A2. No `SKILL.md` under `plugins/` is over 18,000 characters, and a check that `bash scripts/tests/run-all.sh`
  runs fails when one is.
- [ ] A3. After a compaction the run-guard reminder does not tell the agent to load `agents-core:execute-plan`
  while its text is in context.
- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.

A2 in this phase covers `agents-core:execute-plan` only; the other skills and the check in `run-all.sh` are phase 3.

Rule for every file this run writes or commits (plan, briefs, reports, reviews, tests, fixtures): no downstream
repository name, no session id, no transcript text, no private tool name. This repository is public.

## Orchestrator notes

- Work mode task-branch, autonomy L3, branch `feat/context-growth`. BASE is the HEAD at dispatch (after the prerequisite and phase 1 commits).
- Scope fence: `plugins/agents-core/skills/execute-plan/SKILL.md`, `plugins/agents-core/skills/execute-plan/references/`, `plugins/agents-core/hooks/run-guard-remind.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`, and any file whose cross-reference to an execute-plan step moved.
- Out of scope: phases 3 to 6, and the dirty or untracked files under `docs/_plans/` that belong to other work.
- Pointers into the skill: `docs/_plans/_runs/context-growth/replies/aebca495428935da3-1.md` item 7 (11 pointers in 8 files; "step 12" and "step 9" in two of them mean sub-steps of step 5).
- The phase's constraints are explained by `docs/_plans/_runs/context-growth/architecture-review.md` items 3 to 6.
- Text is moved, not rewritten: no rule changes meaning. The frontmatter `description` stays as it is. The limit is measured with `wc -m` on the whole file.
- Each new reference is named in `SKILL.md` at the step that needs it, with when to read it.
- The hooks of this checkout are live in the coordinator's session while the phase runs: `plugins/agents-core/hooks/run-guard-remind.sh` must be valid at every save (`bash -n`), and no other hook file is edited in this phase.
- Follow `agents-extras:writing-for-agents` and `agents-extras:write-a-skill` (load both skills before writing).
- Rule A7 of the plan holds for every file and for the report.
- The report lists every moved block as `block → file §section` and every deletion as `deleted: duplicate of <where>`, and gives the `wc -m` result.
- Delete: only text that duplicates another place, each listed in the report; no code.
- Size: runtime code a few changed lines (the reminder hook); tests about 20 added lines; the skill text moves, about net zero beyond the new entries.
- Check: `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` (~1 s); `python3 scripts/tests/test_codex_compat.py` (~10 s); `bash plugins/agents-core/hooks/tests/test-hooks.sh` (name it in your reply instead if you expect over two minutes); `python3 scripts/build.py --check` (~5 s).
- Report: docs/_plans/_runs/context-growth/phase-2/report.md
- Risk: risky: a rule can be lost or change meaning in a move; the run-guard hook is live and shared with Codex.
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
