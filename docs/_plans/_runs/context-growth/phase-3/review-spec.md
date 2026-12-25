## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:109 — The `long-jobs.md` triggers ("long proof or several jobs", or the completion notification arriving) miss a brief for one long lab run, so the rule "the execution worker arranges one completion notification" may not be read before it is needed; the trigger should cover any long job.
2. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:218 — In "may be incomplete or optimistic. Its checks:", "Its" reads as the self-report's checks, and "verify independently" is no longer in `SKILL.md`, so after a compaction only the pointer is left; "Reviewers verify independently; the checks are in …" fixes both.
3. [M] (diff) plugins/agents-tasks/skills/knowledge-base/references/source-material.md:20 — "The workflow creates a digest at:" lost its antecedent in the move (the `agents-tasks:distill-knowledge` sentence stayed in `SKILL.md`); name the skill here.
Report: docs/_plans/_runs/context-growth/phase-3/review-spec.md

## Evidence
- Item 1, size check: `scripts/tests/test_codex_compat.py:27-32,57-67`. The limit is 18,000, the glob is `plugins/*/skills/*/SKILL.md`, and the message carries path and size. `run-all.sh:37` runs the file.
- Item 1, failing case: it writes 18,000 and 18,001 characters to a temporary directory. A raised limit, `>=`, byte counting or a removed helper each fails it.
- Item 2: `AGENTS.md:45-46` states the same limit, the 20,000-character re-attach reason and the test that enforces it.
- Item 3: a multiline search for any `SKILL.md` under `plugins/` with more than 18,000 characters found none. A control search at a lower threshold (over 17,400) found the three trimmed skills, so the pattern works. A repository-wide glob listed no `SKILL.md` outside `plugins/`.
- Item 4: I compared each removed block in `diff.patch` with its new reference, and read the surrounding text in the new `SKILL.md` files. Table rows, list nesting, the "fenced, reviewed run" condition and the step 1 to 6 numbering are unchanged. The new summaries (ten check names, three plus three standing questions, fix rounds, batch folder, attachment companion) match the moved rules in breadth.
- Item 5: I searched the three skill names under `plugins/` and `scripts/`, including wrapped pointers. Every heading and step pointed at is still in its `SKILL.md`: `sup.py:758,806`, `ask/SKILL.md:31`, `execute-plan` decision classes, the cards' §Long jobs, `spec-workflow` §"Model selection" and §"Recursive mitigation", and the `knowledge-base` §"Source of truth split" and §"Review escapes log" pointers. The reference file names they use are unchanged. The `scripts/` hits name only spec documents.
- Item 6: all eight new references are named by path, with a when-to-read, at the place that needs them. Finding 1 is the one trigger that is narrower than its content.
- Item 7: the report's move list matches the diff's 13 files and blocks. "Deleted: nothing" agrees with the diff.
- Test plan traceability: both new tests map to rows of the report's Test plan.
- Not run: I did not execute `test_codex_compat.py` or `build.py --check`, because I have read-only tools. The execution worker can run `python3 scripts/tests/test_codex_compat.py` (expect `Ran 15 tests`, `OK`) and `python3 scripts/build.py --check` (expect `build: ok`) in the phase worktree. `test-hooks.sh` and `run-all.sh` stay deferred.