# Moved text — phase 3 after fix round 1 (old `SKILL.md` at 382ae54 against the new `SKILL.md` and its skill's references)

Method: each old `SKILL.md` is split into sentences (at `.!?:`) and list items, headings and table rows, with whitespace normalised;
each unit is searched as a substring of the new `SKILL.md` and of every reference of that skill (list markers stripped, `](references/` read as `](`).
"Two places": the unit (over 20 characters) occurs more often in the new files together than in the old `SKILL.md` and old references together.
Old line numbers are the line where the paragraph or item starts. Script not committed. The comparison does not prove order, nesting or placement.

## `plugins/agents-core/skills/unattended-run/`

Old units: 295. Found word for word: 295. Not found word for word: 0. In two places: 0.

Not found: none.

In two places: none.

Sentences in the new `SKILL.md` that are not in the old one (10; new-file line numbers):

- line 23: Read a step's reference when the step starts, and again after a compaction while you are still in that step:
- line 23: a reference does not come back.
- line 35: The lines are Plan, Dependencies, Decision points, Access, Permissions, Autonomy, Shared resources, Duration, Recovery and Notification.
- line 35: What passes each one is in [references/readiness-check.md](references/readiness-check.md).
- line 54: **Standing questions**, each through `agents-core:ask` with its recommended default:
- line 54: three asked every time (the lane cap for a plan with independent phases, a refusal or safety-classifier stop, a shared resource another session holds) and three more for a fenced, reviewed run, meaning phases with `Files:` and a review per phase (fence overrun, a review that rejects a default, a found defect or unrelated red check at the end).
- line 54: Their wording and recommendations are in [references/ask-everything.md](references/ask-everything.md) §"Standing questions".
- line 62: Play each phase back to the owner, then grill the task, until the owner confirms the shared understanding.
- line 62: How:
- line 62: [references/ask-everything.md](references/ask-everything.md) §"Playback and grilling".

## `plugins/agents-core/skills/subagent-protocol/`

Old units: 274. Found word for word: 272. Not found word for word: 2. In two places: 2.

Not found word for word:

- old line 88 (similarity 0.86) → `references/dispatch-details.md:12`
  - old: suggested model class and reasoning effort (see model selection below)
  - new: suggested model class and reasoning effort (see `SKILL.md` §"Model selection")
- old line 204 (similarity 0.86) → `references/dispatch-details.md:54`
  - old: both` reviewer (§"Review round").
  - new: both` reviewer (`SKILL.md` §"Review round").

In two places:

- old line 79, `## Dispatch briefing format`: `SKILL.md`, `references/dispatch-details.md` — a heading, repeated as the reference section title.
- old line 289, `## Recursive mitigation`: `SKILL.md`, `references/dispatch-details.md` — a heading, repeated as the reference section title.

Sentences in the new `SKILL.md` that are not in the old one (11; new-file line numbers):

- line 81: Before writing a dispatch prompt, read [references/dispatch-details.md](references/dispatch-details.md) §"Dispatch briefing format", and §"Implementer brief" for a hand-written implementer brief.
- line 96: Read [references/long-jobs.md](references/long-jobs.md) before briefing any work that needs a long job, and when a job's completion notification arrives.
- line 101: Read [references/research-dispatch.md](references/research-dispatch.md) before researching or briefing, and when the reply arrives.
- line 138: Before dispatching a fix round, read [references/dispatch-details.md](references/dispatch-details.md) §"Fix rounds":
- line 138: who takes it and with which prompt.
- line 176: When you set a reviewer brief's `Stage:` line, read [references/dispatch-details.md](references/dispatch-details.md) §"Review stages".
- line 208: checks in references/dispatch-details.md §"Skepticism directive for reviewers", read before briefing a reviewer or judging its reply.
- line 233: Read references/dispatch-details.md §"Role per dispatch" before choosing a role.
- line 248: Before choosing a cheaper model or a lower effort, read references/dispatch-details.md §"Cheaper models and effort".
- line 254: Why:
- line 254: references/dispatch-details.md §"Recursive mitigation".

## `plugins/agents-tasks/skills/knowledge-base/`

Old units: 248. Found word for word: 246. Not found word for word: 2. In two places: 0.

Not found word for word:

- old line 191 (similarity 0.96) → `references/source-material.md:13`
  - old: Add a `README.md` manifest using `assets/resource-inbox-batch.template.md`, plus committed Markdown files such as `transcript.md`, `notes.md`, or `chat-export.md` when available.
  - new: Add a `README.md` manifest using `assets/resource-inbox-batch.template.md` (in this skill), plus committed Markdown files such as `transcript.md`, `notes.md`, or `chat-export.md` when available.
- old line 198 (similarity 0.67) → `references/source-material.md:20`
  - old: The workflow creates a digest at:
  - new: The `agents-tasks:distill-knowledge` workflow creates a digest at:

In two places: none.

Sentences in the new `SKILL.md` that are not in the old one (7; new-file line numbers):

- line 153: When `CONTEXT_DOCS_DIR` is configured, read [references/external-context.md](references/external-context.md) before you read or write knowledge docs:
- line 153: a central docs repo and repo-specific context have different writable homes.
- line 178: Before adding several files of one source event, read [references/source-material.md](references/source-material.md) §"Inbox batch folder"; before writing a digest, §"Digest".
- line 197: Before adding an attachment, read [references/source-material.md](references/source-material.md) §"Attachment metadata".
- line 205: Before writing a row, read [references/source-material.md](references/source-material.md) §"Source history rows".
- line 235: Before writing or locating a component context, read [references/component-contexts.md](references/component-contexts.md):
- line 235: paths, slug rule, first blockquote, owning area.
