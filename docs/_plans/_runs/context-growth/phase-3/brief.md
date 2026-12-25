# Brief — context-growth · phase 3 of 6: a size limit for every skill

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-3/report.md`

## Goal

Make the pre-commit suite fail on a `SKILL.md` over 18,000 characters, and bring every skill under the limit without losing a rule.

## This phase

Phase 3 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 3: a size limit for every skill

Files: `AGENTS.md`, `scripts/tests/test_codex_compat.py` (it holds the skill rules today), and every `SKILL.md`
over the limit with its `references/`.

- [ ] `scripts/tests/test_codex_compat.py` fails, naming the file and its size, when a `SKILL.md` under `plugins/`
  is over 18,000 characters. A case in the test proves it with an oversize skill written to a temporary directory.
- [ ] `AGENTS.md` §"Writing skills" states the limit and the reason in one bullet.
- [ ] `agents-core:unattended-run`, `agents-core:subagent-protocol`, `agents-tasks:knowledge-base` and any other
  skill over the limit are brought under it the same way as phase 2: material moves to `references/`, section
  headings that other files point at stay, and the report lists each move and deletion.

Checks: `python3 scripts/tests/test_codex_compat.py`; `python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A2. No `SKILL.md` under `plugins/` is over 18,000 characters, and a check that `bash scripts/tests/run-all.sh`
  runs fails when one is.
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

1. `AGENTS.md` (the one bullet in §"Writing skills")
2. `scripts/tests/test_codex_compat.py`
3. `plugins/agents-core/skills/unattended-run/SKILL.md`
4. `plugins/agents-core/skills/unattended-run/references/` (new directory; it does not exist today)
5. `plugins/agents-core/skills/subagent-protocol/SKILL.md`
6. `plugins/agents-core/skills/subagent-protocol/references/`
7. `plugins/agents-tasks/skills/knowledge-base/SKILL.md`
8. `plugins/agents-tasks/skills/knowledge-base/references/`

Plus any file whose cross-reference to moved text must follow the move (report each one).

Must not touch: `plugins/agents-core/skills/execute-plan/`, every file under `hooks/`, `lib/`, `seed/`, `CHANGELOG.md`, `README.md`, `scripts/tests/run-all.sh`. Never hand-edit a generated file (GENERATED banner).

## Facts (verified in the phase 2 tree; re-check with the grep)

Sizes (`wc -m plugins/*/skills/*/SKILL.md | sort -rn | head`):

| SKILL.md | `wc -m` | lines | to cut |
|---|---|---|---|
| `plugins/agents-core/skills/unattended-run/SKILL.md` | 20619 | 278 | at least 2619 |
| `plugins/agents-tasks/skills/knowledge-base/SKILL.md` | 20503 | 375 | at least 2503 |
| `plugins/agents-core/skills/subagent-protocol/SKILL.md` | 20068 | 297 | at least 2068 |

Between 16,000 and 18,000 (under the limit, not in scope): `plugins/agents-tasks/skills/supervise/SKILL.md` 17308; `plugins/agents-core/skills/execute-plan/SKILL.md` 16969. Every other skill is under 16,000.

Phase 5 adds text to `subagent-protocol` (where the reply cap applies). Leave it at 17,500 or less.

Validator: `scripts/tests/test_codex_compat.py`, `SkillContractTests.test_skill_shape_matches_repository_contract` at lines 39-48 (the 500-line assertion is line 46; `grep -n "def test_skill_shape" -A10`). `tempfile` is already imported (line 11). `scripts/tests/run-all.sh` runs it (line 37 in the phase 2 tree; `grep -n test_codex_compat scripts/tests/run-all.sh`). `len(path.read_text(encoding="utf-8"))` counts what `wc -m` counts in a UTF-8 locale.

`AGENTS.md` §"Writing skills" starts at line 37; the 500-line bullet is line 43 (`grep -n "500 lines" AGENTS.md`). The reason for the limit: after a compaction Claude Code re-attaches only the first 20,000 characters of an invoked skill; 18,000 leaves a margin.

Where the size is (characters per section; `grep -n "^##" <file>`):

- `unattended-run`: `## Process` is about 18,900 of the file; its steps are `### 1.` to `### 6.` (step 3 at line 47, step 4 at line 103, step 5 at line 156, step 6 at line 254).
- `subagent-protocol`: `## Fix loop` (line 143) about 3,500; `## Two-stage review` (195) about 2,900; `## Artifacts as files, verdicts in chat` (53) about 2,200; `## Model selection` (255) about 2,200.
- `knowledge-base`: `## Source of truth split` (41) about 5,200; `## Discovery Order` (123) about 3,000; `## Raw knowledge ingestion` (171) about 2,200.

Headings and numbers other files point at; they stay in `SKILL.md` (search again with `grep -rn "<skill-name>" plugins scripts`, and remember a pointer can wrap over two lines):

- `unattended-run`: step 3 (`plugins/agents-core/lib/sup.py` near lines 758 and 806) and step 5, the decision classes (`plugins/agents-core/skills/ask/SKILL.md:31`, `plugins/agents-core/skills/execute-plan/SKILL.md` near lines 51, 77, 148, 181). Keep step numbers 1 to 6.
- `subagent-protocol`: §"Status vocabulary", §"Dispatch briefing format", §"Long jobs" (the `implementer` and `execution-worker` cards and their generated Codex TOML), §"Research dispatch", §"Escalation rules", §"Fix loop", §"Escape ratchet", §"Two-stage review", §"Review round", §"Peer check" (also `plugins/agents-core/seed/AGENTS.md`), §"Model selection", §"Recursive mitigation"; the report contract and the reply cap under §"Artifacts as files, verdicts in chat" and §"Report format". `references/peer-check.md` is named by `hooks/block-dangerous-bash.sh`, the seed and several skills: keep the file name.
- `knowledge-base`: §"Source of truth split" (six `agents-tasks` skills), §"Review escapes log" (`subagent-protocol`); `references/adr-convention.md`, `design-convention.md`, `runbook-convention.md`, `generated-artifacts.md` keep their names; `scripts/design_tree.py` stays (`plugins/agents-tasks/bin/at-design`).

## Test first

1. Add the check as a function that takes skill paths and returns the offenders with their size, use it in the contract test (the message names the file and the size), and add a case that writes an oversize `SKILL.md` to a `tempfile.TemporaryDirectory()` and asserts it is reported, with one at exactly 18,000 characters not reported.
2. Run `python3 scripts/tests/test_codex_compat.py` before trimming any skill: it must fail and name the three files above. Record that output in the report.
3. Trim the skills; run it again: it passes.

## How to move text

As in phase 2: text is moved, not rewritten, and no rule changes meaning. Frontmatter `description` stays as it is. Each moved block leaves in `SKILL.md` what it is for, the reference to read and when. `SKILL.md` alone comes back after a compaction, so a rule that must hold at all times stays in it. The report lists every moved block as `block → file §section`, every deletion as `deleted: duplicate of <where>`, and the final `wc -m` of each skill.

## Checks

Run yourself:

- `python3 scripts/tests/test_codex_compat.py`
- `python3 scripts/build.py` when a generator source changed, then `python3 scripts/build.py --check`
- `wc -m plugins/agents-core/skills/unattended-run/SKILL.md plugins/agents-core/skills/subagent-protocol/SKILL.md plugins/agents-tasks/skills/knowledge-base/SKILL.md`

Deferred checks (do not run them: list them under `## Deferred checks` in the report; the execution worker runs them):

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`
- `bash scripts/tests/run-all.sh`

## Working rules

- Work only in the phase worktree whose root the dispatch message gives. Do not commit and do not stage; `git add -N` new files.
- BASE is the HEAD of that worktree at dispatch. It is expected to hold phase 1 and the earlier phases; run `git log --oneline -8` and report if it does not.
- Write the report to `docs/_plans/_runs/context-growth/phase-3/report.md` in the main checkout (the dispatch message gives its root), not in the phase worktree. That file is your only write outside the worktree.
- Repo-relative paths only in every file you write: never an absolute worktree path, a system temporary path, a session id or the name of another repository. The repository is public (rule A7 of the plan).
- Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.
- Do not edit outside the scope fence; report NEEDS_CONTEXT instead.
- One module or question per thread. Write findings to the report as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.

Delete: only text that duplicates another place, each listed in the report.
Size: about 30 added test lines and 1 line in AGENTS.md; skill text moves, about net zero beyond the new entries.
Risk: a rule can be lost or change meaning in a move.

## Report contract

- Write `## Test plan` first in your report, before code: one row per behaviour in this phase's checklist, the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.
- The report holds the `## Status:` block, files changed, every check you ran with its result, and a `## Deferred checks` list with the exact commands.
- A prompt naming `Report path:`: write the report there and reply in at most 15 lines, ending with the `## Status:` block (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`).

## Open

- The plan says "`agents-core:unattended-run`, ... and any other skill over the limit". Today only the three named skills are over; no other file needs trimming.
- The plan's `Files:` line does not list files that hold cross-references to moved text; the fence above allows them.
- The 500-line limit stays as it is, also in `plugins/agents-extras/skills/write-a-skill/SKILL.md` and `writing-for-agents/references/skill-mechanics.md`; the plan does not ask to add the character limit there.
