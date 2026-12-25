## Test plan

| Behaviour (phase checklist) | Lowest layer | Test |
|---|---|---|
| The suite fails, naming file and size, on a `SKILL.md` under `plugins/` over 18,000 characters | unit, `scripts/tests/test_codex_compat.py` | `test_no_skill_is_over_the_reattach_limit` (real skills) |
| The check reports an oversize skill and passes one at exactly 18,000 characters | unit, temporary directory | `test_a_skill_over_18000_characters_is_reported_with_its_size` |
| `AGENTS.md` states the limit and reason | none (prose) | - |
| The three skills are under the limit, moves lose no rule | the first test above; sentence comparison by script | - |

Fixtures: two generated `SKILL.md` files in a temporary directory, 18,000 and 18,001 characters, one line each.

One case more than the brief's wording: the real-skills check is its own test, so the failure message is not buried in a subtest.

## Sizes (`wc -m`)

| SKILL.md | before | after |
|---|---|---|
| `plugins/agents-core/skills/unattended-run/SKILL.md` | 20619 | 17770 |
| `plugins/agents-core/skills/subagent-protocol/SKILL.md` | 20068 | 17486 |
| `plugins/agents-tasks/skills/knowledge-base/SKILL.md` | 20503 | 17767 |

## Moves (block → file §section)

`plugins/agents-core/skills/unattended-run/`

- step 2 readiness table → `references/readiness-check.md`
- step 3 "Asked every time" bullet with questions 1-6 and the `at sup ready --pack` sentence → `references/ask-everything.md` §"Standing questions"
- step 3 "Play it back" and "Grill the task" items → `references/ask-everything.md` §"Playback and grilling"

`plugins/agents-core/skills/subagent-protocol/`

- §"Dispatch briefing format", implementer brief lines paragraph → `references/dispatch-details.md` §"Implementer brief"
- §"Model selection", role table → same file §"Role per dispatch"; "plan is specific enough" paragraph → §"Cheaper models and effort"
- §"Fix loop", round table → §"Fix rounds"
- §"Two-stage review", `Stage:` paragraph → §"Review stages"
- §"Recursive mitigation", "This prevents" list → §"Recursive mitigation"
- §"Skepticism directive for reviewers", "Verify independently" list → §"Skepticism directive for reviewers" (heading and first sentence stay)
- §"Long jobs", bullets "completion notification", "Split the fix from its proof", "several jobs" → `references/long-jobs.md`
- §"Research dispatch", all after the first sentence → `references/research-dispatch.md`

`plugins/agents-tasks/skills/knowledge-base/`

- §"Discovery Order", `CONTEXT_DOCS_DIR` central and repo-specific homes → `references/external-context.md` ("In-repo docs may still be read..." stays)
- §"Raw knowledge ingestion", batch folder → `references/source-material.md` §"Inbox batch folder" (the "stay ignored or external by default" sentence stays); digest path and contents → §"Digest" (the promotion rule stays)
- §"Durable attachments", metadata list and binary paragraph → same file §"Attachment metadata"
- §"Area source history", row fields → same file §"Source history rows"
- §"Component contexts", whole body → `references/component-contexts.md`

Deleted: nothing. Cross-reference updates outside the three skills: none needed; every heading and step number stays.

## Sentence comparison

Script: splits each old `SKILL.md` into sentences and list or table lines, normalises whitespace, searches the new `SKILL.md` plus its references. unattended-run 205 units, subagent-protocol 226, knowledge-base 226: 0 not found word for word. It does not prove order or placement.

New text in `SKILL.md` (not moved, check for breadth): each pointer line with its short summary. The ones that restate a condition:

- unattended-run step 2: the ten check names.
- unattended-run step 3: standing questions, three every time (lane cap only for a plan with independent phases) and three for a fenced, reviewed run; playback and grilling until the owner confirms.
- subagent-protocol §"Fix loop": rounds 1-2 same implementer (fresh with the findings file where it cannot be resumed), round 3 and later a fresh one on the strongest class.
- knowledge-base: "Several files of one source event go in one inbox batch folder."; "Every attachment gets a nearby Markdown companion or index".

The usage-limit paragraph stays in `SKILL.md`: it decides without the owner.

## Test-first output (before any skill was trimmed)

`python3 scripts/tests/test_codex_compat.py`, exit non-zero:

```
AssertionError: Lists differ: [...] != []
- ['plugins/agents-core/skills/subagent-protocol/SKILL.md: 20068 characters',
-  'plugins/agents-core/skills/unattended-run/SKILL.md: 20619 characters',
-  'plugins/agents-tasks/skills/knowledge-base/SKILL.md: 20503 characters'] : a SKILL.md holds at most 18000 characters; move detail to references/
Ran 15 tests
FAILED (failures=1)
```

## Checks

- `python3 scripts/tests/test_codex_compat.py`: `Ran 15 tests` `OK`
- `python3 scripts/build.py --check`: `build: ok`
- `python3 scripts/tests/test_skill_commands.py` (extra, cheap): `Ran 2 tests` `OK`
- `git diff --check`: clean
- `wc -m`: table above

## Deferred checks

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`
- `bash scripts/tests/run-all.sh`

## Files changed (this phase)

`git diff --stat 382ae54` limited to this phase's paths (new files are `git add -N`):

```
 AGENTS.md                                                             |   2 +
 plugins/agents-core/skills/subagent-protocol/SKILL.md                 |  66 +++++---------------
 .../skills/subagent-protocol/references/dispatch-details.md           |  62 +++++++++++++++++++
 plugins/agents-core/skills/subagent-protocol/references/long-jobs.md  |  12 ++++
 .../skills/subagent-protocol/references/research-dispatch.md          |  10 +++
 plugins/agents-core/skills/unattended-run/SKILL.md                    |  50 +++------------
 .../agents-core/skills/unattended-run/references/ask-everything.md    |  37 +++++++++++
 .../agents-core/skills/unattended-run/references/readiness-check.md   |  16 +++++
 plugins/agents-tasks/skills/knowledge-base/SKILL.md                   | 106 ++++----------------------------
 .../skills/knowledge-base/references/component-contexts.md            |  45 ++++++++++++++
 .../agents-tasks/skills/knowledge-base/references/external-context.md |  15 +++++
 .../agents-tasks/skills/knowledge-base/references/source-material.md  |  54 ++++++++++++++++
 scripts/tests/test_codex_compat.py                                    |  19 ++++++
 13 files changed, 310 insertions(+), 184 deletions(-)
```

Growth note: the references add headings and each `SKILL.md` adds pointer lines, so the net is about +126 lines; the brief expected about net zero beyond the new entries.

## Status: DONE_WITH_CONCERNS
## Summary: 18,000-character limit enforced by the compat test; three skills brought under it by moving blocks to references.
## Concerns: pointer summaries are new prose and need a reviewer's read for breadth; knowledge-base and unattended-run have about 230-270 characters of margin left.
## Files changed: `AGENTS.md`, `scripts/tests/test_codex_compat.py`, three `SKILL.md`, eight new reference files.
## Not checked: hook tests and `run-all.sh` (deferred); no agent run has exercised whether the pointers get followed.

## Fix round 1

Fixed:

- I1: `unattended-run` §"Process" now says once to read a step's reference when the step starts and again after a compaction; the two "read it when step N starts" clauses went.
- I2: the parallel-reviewers sentence with "a spec `FAIL` still sends the slice back" is back in `subagent-protocol` §"Two-stage review" word for word; the trigger is now "When you set a reviewer brief's `Stage:` line".
- Quality 3: the effort-before-model-class sentence is back in `SKILL.md`; 4 (with spec 2): "Verify independently:" is back; 5: research trigger covers researching and the reply; 6: external-root pointer says before what and names two writable homes; 7: "(in this skill)" added to the batch template path; 8: `SKILL.md §"Review round"`; 9: the who-runs-each-round summary went; 10: the batch-folder and attachment rules are no longer restated.
- Spec 1: long-jobs trigger covers any long job. Spec 3: the digest sentence names `agents-tasks:distill-knowledge`.

Left: none of the Minor items.

Room: §"Dispatch briefing format" body → `references/dispatch-details.md` §"Dispatch briefing format" (heading stays). One wording change inside it: "(see model selection below)" became "(see `SKILL.md` §"Model selection")". Not moved: `unattended-run` §6 and Quality bar (the review says the report steps are lost after a compaction, and §6 holds limits on asking the owner); `knowledge-base` §"Discovery Order" list (the lookup order would be lost). Both stay above the 17,000 target.

`wc -m`: unattended-run 17856, subagent-protocol 16495, knowledge-base 17805.

Sentence comparison: 4 units differ, each an intended edit (quality 7 and 8, spec 3, the model-selection pointer).

No new reference files. Checks: `test_codex_compat.py` 15 OK; `build.py --check` ok; `test_skill_commands.py` 2 OK; `git diff --check` clean. Deferred checks unchanged. The sizes, moves and diff stat above this section are from before the round.

## Status: DONE
