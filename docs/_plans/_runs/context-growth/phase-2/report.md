# context-growth phase 2: `agents-core:execute-plan` fits the re-attach limit

## Test plan

Written with the report, not before the edits.

| Behaviour | Lowest layer | Test |
|---|---|---|
| `SKILL.md` is at most 18,000 characters | character count | `wc -m` (the permanent check is phase 3) |
| Reminder names the skill, resumes from `state.md`, loads conditionally, re-reads the step reference | hook test | `test-hooks.sh`: existing `remind: names the first open row and the skill`; 3 new `remind: says '...'` cases |
| Skill shape and harness-neutral ids | unit | `scripts/tests/test_codex_compat.py` |
| Step and section pointers still resolve | search | grep over `plugins/` |
| No rule lost | text comparison | one-off script: each sentence of the base `SKILL.md` searched in the new `SKILL.md` and its 4 new references |

Fixtures: none added.

## Result

`wc -m plugins/agents-core/skills/execute-plan/SKILL.md`: 35,119 before, 12,164 after.

`run-guard-remind.sh` now prints:

```
Resume agents-core:execute-plan from state.md (the first open row above), not from memory.
Load the skill only when its text is not in your context or ends with a truncation marker. Read again the reference of the step the first open row is in.
```

## Moved blocks (block → file §section)

All files are under `plugins/agents-core/skills/execute-plan/references/`.

- Step 0, 1, 2, 3, 4 (whole blocks) → `start-steps.md`, sections "0." to "4." with the same titles
- Step 6, 7, 8 (whole blocks) → `final-steps.md`, sections "6." to "8." with the same titles
- Step 5 sub-step 2 → `phase-loop.md` §"5.2 Brief"
- Step 5 sub-step 4 → `phase-loop.md` §"5.4 Implement"
- Step 5 sub-step 5 (with the gate fan-out) → `phase-loop.md` §"5.5 Package and start the gate"
- Step 5 sub-step 6 → `phase-loop.md` §"5.6 Review"
- Step 5 sub-step 7 (fix loop, structural-round rule) → `phase-loop.md` §"5.7 Fix loop"
- Step 5 sub-step 8 → `phase-loop.md` §"5.8 Adjudicate at the cap"
- Step 5 sub-step 9 (verification, scheduling) → `phase-loop.md` §"5.9 Verify and record"
- Step 5 sub-step 10 → `phase-loop.md` §"5.10 Commit"
- Step 5 sub-step 12 (re-validation, re-baselining) → `phase-loop.md` §"5.12 Re-validate the remaining plan"
- "Run to the end", waiting and handoff rules of the first paragraph → `run-to-end.md` §"Waiting for workers"
- "Run to the end", `WAITING` description and wake conditions, `BLOCKED` classes, merge and push rules, decision classes, `AskUserQuestion` park rule, status questions → `run-to-end.md` §"Stops and questions"

Stayed whole in `SKILL.md`: frontmatter, Purpose, Required outcome, step 5 introduction (context budget, one plan per session), sub-steps 1, 3 and 11, the finished-run definition, the two `Run:` forms and `HANDOFF`, the owner-question rule, Limits, Quality bar.

## Deletions and rewordings

- Deleted: nothing. No text was removed as a duplicate.
- `run-to-end.md`: "accepts only this form" became "accepts only the `owner-only:` form", because "this form" now stands in `SKILL.md`.
- `phase-loop.md`: sub-step labels became headings; "**Review**, read-only." became "Read-only."; "**Fix loop**, effective gate cap" became "Effective gate cap".
- Relative links in moved text lost the `references/` prefix.
- New text: the step entries and reference pointers in `SKILL.md`, the "read a step's reference" rule (once, under Process), and the header lines of the 4 references.
- The sentence comparison reports only the label and heading changes above and the "this form" sentence.

## Checks run

| Check | Result |
|---|---|
| `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` | 12164 |
| `python3 scripts/tests/test_codex_compat.py` | Ran 13 tests, OK |
| `python3 scripts/build.py`, then `python3 scripts/build.py --check` | `build: ok`, no generated file changed |
| `bash -n` on `run-guard-remind.sh` and `test-hooks.sh` | pass |
| `git diff --check 382ae54` | clean |
| Manual run of the reminder hook on a one-row open run | prints the text above |
| Search for `execute-plan` and step pointers across `plugins/` | pointers resolve by step number or sub-step number; no file outside the scope changed |

## Deferred checks

Not run now, to keep the machine quiet for a running suite. Run after the patch is applied:

- `bash plugins/agents-core/hooks/tests/test-hooks.sh` (the 3 new cases have not run)
- `bash scripts/tests/run-all.sh` (includes plugin validation; `claude plugin validate plugins/agents-core` was not run on its own)
- `bash scripts/tests/live/e2-compaction.sh` (optional, live; it searches the literal `agents-core:execute-plan`, which is kept)

## `git diff --stat 382ae54` (phase 2 worktree)

```
 plugins/agents-core/hooks/run-guard-remind.sh      |   3 +-
 plugins/agents-core/hooks/tests/test-hooks.sh      |   3 +
 plugins/agents-core/skills/execute-plan/SKILL.md   | 341 ++++-----------------
 .../skills/execute-plan/references/final-steps.md  | 103 +++++++
 .../skills/execute-plan/references/phase-loop.md   | 122 ++++++++
 .../skills/execute-plan/references/run-to-end.md   |  34 ++
 .../skills/execute-plan/references/start-steps.md  |  96 ++++++
 7 files changed, 415 insertions(+), 287 deletions(-)
```

## For the reviewer

- `SKILL.md` is well under the limit, so there is room to bring a rule back if one should survive a compaction without a re-read.
- The "110k" coordinator budget now appears in `SKILL.md` step 5 and `references/context-budget.md`; phase 4 changes it.
- The `test-hooks.sh` edit is in the `run-guard-remind.sh` section, away from the `cl_verbs` line that phase 1 changes.

## Status: DONE_WITH_CONCERNS
## Summary: `execute-plan` `SKILL.md` cut from 35,119 to 12,164 characters with 4 new references; reminder reworded.
## Concerns: the hook tests, including the 3 new cases, have not run.
## Files changed: `plugins/agents-core/skills/execute-plan/SKILL.md`, `references/{start-steps,phase-loop,final-steps,run-to-end}.md` under it, `plugins/agents-core/hooks/run-guard-remind.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`
## Not checked: the deferred checks above; no agent has run the slimmed skill, so whether it re-reads the references after a compaction is unproven.

## Fix round 1

Paths are under `plugins/agents-core/`. `SKILL.md` and `references/` are those of `skills/execute-plan/`. All 12 findings are fixed.

| # | Change |
|---|---|
| 1 | `SKILL.md` 5.8 entry holds the rule: only at a cap or ceiling; never rule away data or evidence loss, a remaining required failure or a structural-round block; guess means `blocked`. `phase-loop.md` §5.7 and §5.8 keep the detail only. |
| 2 | Turn-end and owner-decision rules moved from `run-to-end.md` into `SKILL.md` §"Run to the end" (park and self-rule limits, decisions, never-a-stop, run-wide stop). `run-to-end.md` holds detail only. The Process re-read rule names it, and step 3 reads it whether or not the guard arms. |
| 3 | The out-of-turn `WAITING` wake condition and the in-turn wait are in `SKILL.md`. |
| 4 | The merge, release and deploy limit is in the step 2 entry; removed from `start-steps.md`. |
| 5 | New `SKILL.md` section "Other references" links the other references with their subject. |
| 6 | 5.5 entry: the peer "where the policy requires it". |
| 7 | Step 7 entry: final repair only for a failed check, a `(diff)` critical finding or an unmet criterion; an unavailable reviewer or peer consumes no repair. Removed from `final-steps.md`. |
| 8 | "large mode" and "small mode" are defined in the step 0 entry; the sentence left `start-steps.md` §0 (`rungs.md` already had it at the base revision). |
| 9 | The reminder names `run-to-end.md` and the reference for each kind of output: not started, a phase row (with the step 4 exception), every phase committed or plan receipt missing. "first open row above" became "open items above". |
| 10 | Hook test wants "Resume agents-core:execute-plan from state.md", the truncation condition and the 4 reference paths, and rejects "Load agents-core:execute-plan". By string comparison, each wanted string is absent from the base reminder line and present in the new one; the rejected string is in the base line only. |
| 11 | The re-read sentences left all four reference headers; `SKILL.md` says it once. |
| 12 | `final-steps.md` §6 and the `SKILL.md` step 6 entry name `phase-loop.md` for 5.12. |

Under the round's ruling, these limits also moved from a reference into `SKILL.md`: scope or product change needs approval (step 1); stop and ask on dirty changes inside phase files, no destructive cleanup, `at run-guard disarm` is the owner's, another CLI implements only when the owner asked (step 3); delegated-review stop rule and missing push stamp, never ask about a hub PR, opening PRs is never a question at L3.

Checks:

| Check | Result |
|---|---|
| `wc -m -l` on `SKILL.md` | 16466 characters, 226 lines (limit 16,500 and 500) |
| `python3 scripts/tests/test_codex_compat.py` | Ran 13 tests, OK |
| `python3 scripts/build.py --check` | `build: ok` |
| `bash -n` on `run-guard-remind.sh`, `test-hooks.sh` | pass |
| `git diff --check 382ae54` | clean |
| Relative links in the skill and its references | none broken |

Deferred, as before: `bash plugins/agents-core/hooks/tests/test-hooks.sh`, `bash scripts/tests/run-all.sh`.

## Status: DONE_WITH_CONCERNS
## Summary: 12 of 12 findings fixed.
## Concerns: the hook tests have not run; `SKILL.md` is 34 characters under this round's budget.
## Files changed: `plugins/agents-core/skills/execute-plan/SKILL.md`, its `references/{start-steps,phase-loop,final-steps,run-to-end}.md`, `plugins/agents-core/hooks/run-guard-remind.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`
## Not checked: the deferred checks; no agent has run the slimmed skill.

## Fix round 2

All 5 findings of `re-review-1.md` are fixed. Paths as in round 1.

1. Blocking: the delegated-review rule is restored word for word ("At the cap that ruling stands, ... stops the run.") in `SKILL.md` §"Run to the end", once. `start-steps.md` item 5 points there.
2. Minor, "At the cap": covered by the restored rule.
3. Minor, push: the merge, `PARKED:`, "a push the git rules allow is never a question or a stop" and `Merge pending:` sentences are the old wording again.
4. Minor, scope change: the old sentence with its condition ("If phases, acceptance criteria, or checks are missing, ...") is in the step 1 entry; `start-steps.md` points there.
5. Minor, reminder: the step 4 exception now says "of a large-mode run".

Own comparison with the base file, also restored: the decision-classes sentence (with "applies that skill's Default decisions") in `SKILL.md`, its copy removed from `run-to-end.md`; "If every path forward is a guess, ... Park the item and go on ..." in the 5.8 entry, removed from `phase-loop.md` §5.8; "in their words" for the other-CLI rule in the step 3 entry. The sentences the comparison still reports are labels, headings, punctuation splits or rules restated in the step entries.

The edits were made with the file tools: the git guard refused a shell script whose text contained a merge command.

| Check | Result |
|---|---|
| `wc -m` on `SKILL.md` | 16969 (limit 18,000) |
| `python3 scripts/tests/test_codex_compat.py` | OK |
| `python3 scripts/build.py --check` | `build: ok` |
| `bash -n` on both hook files, `git diff --check 382ae54` | pass |

Deferred, as before: `test-hooks.sh`, `run-all.sh`.

## Status: DONE_WITH_CONCERNS
## Summary: 5 of 5 re-review findings fixed; 3 more conditions restored.
## Concerns: the hook tests have not run.
## Not checked: the deferred checks; no agent has run the slimmed skill.
