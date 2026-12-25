# Check of fix round 1 — phase 3

Old: `SKILL.md` at 382ae54. New: the phase worktree after the round. `moved-text.md`, `size-fix-1.md`, `fix-1.patch` and `diff.patch` are beside this file.

## a. Every old unit is in the new `SKILL.md` or the skill's references word for word — FAIL

Evidence: missing per skill: `unattended-run` 0 of 295, `subagent-protocol` 2 of 274, `knowledge-base` 2 of 248. Total 4.
Each of the four is an edit that the report's `## Fix round 1` names (review-quality items 7 and 8, review-spec item 3, the model-selection pointer).

- old line 88 (similarity 0.86) → `plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md:12`
  - old: suggested model class and reasoning effort (see model selection below)
  - new: suggested model class and reasoning effort (see `SKILL.md` §"Model selection")
- old line 204 (similarity 0.86) → `plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md:54`
  - old: both` reviewer (§"Review round").
  - new: both` reviewer (`SKILL.md` §"Review round").
- old line 191 (similarity 0.96) → `plugins/agents-tasks/skills/knowledge-base/references/source-material.md:13`
  - old: Add a `README.md` manifest using `assets/resource-inbox-batch.template.md`, plus committed Markdown files such as `transcript.md`, `notes.md`, or `chat-export.md` when available.
  - new: Add a `README.md` manifest using `assets/resource-inbox-batch.template.md` (in this skill), plus committed Markdown files such as `transcript.md`, `notes.md`, or `chat-export.md` when available.
- old line 198 (similarity 0.67) → `plugins/agents-tasks/skills/knowledge-base/references/source-material.md:20`
  - old: The workflow creates a digest at:
  - new: The `agents-tasks:distill-knowledge` workflow creates a digest at:

## b. The spec `FAIL` sentence — PASS

Evidence: the sentence “When the parent owns the merge of verdicts, […] a spec `FAIL` still sends the slice back before quality findings are acted on.” occurs once in the old `SKILL.md`, once in the new `SKILL.md` (from line 176, word for word after whitespace normalisation) and 0 times in any `subagent-protocol` reference.

## c. Units in two places

Evidence: `unattended-run` 0, `subagent-protocol` 2, `knowledge-base` 0.

- old line 79, `## Dispatch briefing format`: `SKILL.md`, `references/dispatch-details.md` — a heading, repeated as the reference section title.
- old line 289, `## Recursive mitigation`: `SKILL.md`, `references/dispatch-details.md` — a heading, repeated as the reference section title.

## d. Sentences the round added or changed in the three `SKILL.md` files

Evidence: 15 sentences, 2 marked. None of the marks is a missing `only`, `never`, `unless`, `except`, named exception or decider; both are other conditions. Re-wrapped lines with unchanged words are not listed.

1. `unattended-run` line 23
   - new: Read a step's reference when the step starts, and again after a compaction while you are still in that step: a reference does not come back.
   - old: no old sentence
2. `unattended-run` line 35
   - new: What passes each one is in [references/readiness-check.md](references/readiness-check.md).
   - old: no old sentence
3. `unattended-run` line 54
   - new: Their wording and recommendations are in [references/ask-everything.md](references/ask-everything.md) §"Standing questions".
   - old: no old sentence
4. `subagent-protocol` line 81
   - new: Before writing a dispatch prompt, read [references/dispatch-details.md](references/dispatch-details.md) §"Dispatch briefing format", and §"Implementer brief" for a hand-written implementer brief.
   - old: When dispatching a subagent, the parent must construct a self-contained prompt with: […] / A brief for an implementer that no command generated also carries one labelled line each for `Scope fence:`, […]
5. `subagent-protocol` line 96
   - new: Read [references/long-jobs.md](references/long-jobs.md) before briefing any work that needs a long job, and when a job's completion notification arrives.
   - old: no old sentence
6. `subagent-protocol` line 101
   - new: Read [references/research-dispatch.md](references/research-dispatch.md) before researching or briefing, and when the reply arrives.
   - old: no old sentence
7. `subagent-protocol` line 138
   - new: Before dispatching a fix round, read [references/dispatch-details.md](references/dispatch-details.md) §"Fix rounds": who takes it and with which prompt.
   - old: no old sentence
8. `subagent-protocol` line 176
   - new: When the parent owns the merge of verdicts, the two stages may run as two parallel read-only reviewers on the same diff; a spec `FAIL` still sends the slice back before quality findings are acted on.
   - old: the same sentence, word for word
9. `subagent-protocol` line 176
   - new: When you set a reviewer brief's `Stage:` line, read [references/dispatch-details.md](references/dispatch-details.md) §"Review stages".
   - old: The brief's `Stage: spec | quality | both` line selects what a `reviewer` runs.
10. `subagent-protocol` line 208
   - new: Verify independently: checks in references/dispatch-details.md §"Skepticism directive for reviewers", read before briefing a reviewer or judging its reply.
   - old: Verify independently: (first words kept; the list after it moved)
11. `subagent-protocol` line 248
   - new: Raise effort before raising the model class when a dispatch came back shallow rather than wrong.
   - old: the same sentence, word for word
12. `subagent-protocol` line 248 — MARK: the condition "When the plan is specific enough (…)" is not in the line.
   - new: Before choosing a cheaper model or a lower effort, read references/dispatch-details.md §"Cheaper models and effort".
   - old: When the plan is specific enough (exact file paths, code snippets, acceptance criteria), cheaper models and lower effort execute reliably.
13. `knowledge-base` line 153 — MARK: the qualifier "as a central docs repo" is not in the condition of the line.
   - new: When `CONTEXT_DOCS_DIR` is configured, read [references/external-context.md](references/external-context.md) before you read or write knowledge docs: a central docs repo and repo-specific context have different writable homes.
   - old: When `CONTEXT_DOCS_DIR` is configured as a central docs repo, use `$CONTEXT_DOCS_DIR/resources/<area>/` as the canonical writable home for shared cross-repo area docs, […] / For repo-specific external context, use `$CONTEXT_DOCS_DIR/<source-repo>/` as the writable knowledge root for that source repo:
14. `knowledge-base` line 178
   - new: Before adding several files of one source event, read [references/source-material.md](references/source-material.md) §"Inbox batch folder"; before writing a digest, §"Digest".
   - old: When several files belong to one source event, create an inbox batch folder:
15. `knowledge-base` line 197
   - new: Before adding an attachment, read [references/source-material.md](references/source-material.md) §"Attachment metadata".
   - old: Add a nearby Markdown companion file or an attachment index, such as `README.md`, with:

Removed from the three `SKILL.md` files by the round (against the first packaging):

- `unattended-run`: “read it when step 2 starts” and “read it when step 3 starts” (sentence 1 covers every step).
- `subagent-protocol`: the body of §"Dispatch briefing format" (now in the reference, including “Do not assume the subagent inherits any context from the parent session. The briefing prompt is the sole data channel.”); the line “Rounds 1–2 go to the same implementer (a fresh dispatch with the findings file where it cannot be resumed), round 3 and later to a fresh one on the strongest model class.”; “Its checks:” and “read before briefing one”; “Before briefing a reviewer, read […] §"Review stages"”; “Before changing a model or effort, read […]”.
- `knowledge-base`: “Several files of one source event go in one inbox batch folder.”; “Every attachment gets a nearby Markdown companion or index”.

## e. Limit, test, links — PASS

- Evidence: all 79 `SKILL.md` files in the worktree are at or under 18,000 characters; largest `unattended-run` 17856, `knowledge-base` 17805, `supervise` 17308, `execute-plan` 16969, `subagent-protocol` 16495.
- Evidence: `python3 scripts/tests/test_codex_compat.py` in the worktree: `Ran 15 tests`, `OK`, exit 0.
- Evidence: every markdown link to `references/*.md` in the three `SKILL.md` files resolves in its own skill, as do the bare mentions of their own references. The other bare paths name another skill and resolve there: `agents-core:execute-plan` `revalidate.md`, `context-budget.md`, `run-state.md`, `runtime-claude.md`, `scripted-driver.md`; `agents-extras:github-triage` `AGENT-BRIEF.md`.

## f. No phase 2 file changed — PASS

- Evidence: the 7 phase 2 files (4 `execute-plan` references, its `SKILL.md`, `run-guard-remind.sh`, `test-hooks.sh`) are byte-identical (`cmp`) to 382ae54 plus `phase-2/diff.patch`.
- Evidence: `fix-1.patch` touches 5 files: the `SKILL.md` of the three skills, `subagent-protocol/references/dispatch-details.md` and `knowledge-base/references/source-material.md`.

Verdict: FAIL

Failing check: (a), 4 units not word for word (the intended edits listed there). (b), (e) and (f) hold.
