## Status: DONE
## Verdict: PASS
## Findings: 10 (C:0 I:2 M:8)
1. [I] (diff) plugins/agents-core/skills/unattended-run/SKILL.md:34,56 — "read it when step N starts", with no re-read after compaction (the phase 2 rule). A compaction mid-grilling leaves only question labels, so the agent invents recommendations, e.g. stopping another session's process.
2. [I] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:190 — "spec FAIL holds quality findings" for parallel reviewers moved out, and its trigger is "before briefing". A parent compacted while waiting follows §"Fix loop" (merge all, one round) and fixes quality findings on a slice that failed spec.
3. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:257 — the pointer lost "raise effort before model class when shallow", so a shallow result can be re-dispatched on a costlier model.
4. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:218 — "Verify independently" moved out, so a compacted parent adjudicating replies can accept an implementer's self-report.
5. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:117 — the only trigger is "before writing its brief". Inline research writes no brief, so it misses the cite-every-claim rule. After a compaction the parent also misses "graduate conclusions" when the reply arrives.
6. [M] (diff) plugins/agents-tasks/skills/knowledge-base/SKILL.md:153 — "read ... first" does not say before what, and the line drops the two writable homes. A writer can file a repo-specific runbook under `$CONTEXT_DOCS_DIR/resources/<area>/`.
7. [M] (diff) plugins/agents-tasks/skills/knowledge-base/references/source-material.md:14 — `assets/resource-inbox-batch.template.md` does not resolve from `references/`; sibling references add "(in this skill)".
8. [M] (diff) plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md:41 — `(§"Review round")` names no file, and this reference has no such section; write `SKILL.md §"Review round"`.
9. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:151 — who runs each fix round is stated in full here and in references/dispatch-details.md §"Fix rounds", so an edit to one leaves the other stale.
10. [M] (diff) plugins/agents-tasks/skills/knowledge-base/SKILL.md:175,197 — the batch-folder and attachment-companion rules are stated again in references/source-material.md, so the copies can drift.
## Evidence
- Judge 1: pointer lines read in all three `SKILL.md` files. The fix-round, standing-question and playback summaries match the old conditions; the weak ones are findings 2-6.
- Judge 2: status vocabulary, report contract, reply cap, fix-loop cap, `Ruling:`, decision classes and default decisions all stay. No moved block holds an owner-only or hook-enforced rule.
- Judge 4, 5: references are one level deep, and `coordinator-tools.sh:291` lets a coordinator read the agents-core ones. Skill ids are full and wording is harness-neutral.
- Judge 6: the test is sound. A byte count flags the at-limit fixture, and a limit raised to 20,000 misses the 18,001 one. The inventory assertion (79) blocks an empty scan, the glob covers every `SKILL.md` found, and `run-all.sh:37` and CI run it. No finding.
- Size: nothing flagged; the test adds 19 lines, and pointers and headings explain the text growth. Tests were not run.
- Judge 7: sizes below are hand estimates (I cannot run `wc`), with about 200-250 characters kept for pointers. Confirm with `wc -m` after any move.
  - `unattended-run`: §6 body (lines 226-237, ~900) plus §"Quality bar" bullets (241-248, ~620) = ~1,520, leaving ~1,500 room. Lost after compaction: the report steps, so keep `at task report` in the pointer.
  - `subagent-protocol`: §"Dispatch briefing format" body (lines 81-92, ~1,280), leaving ~1,600 room. Lost after compaction: the field list, such as scope fence and shared-resource lease, until re-read before a brief. Phase 5's 17,500 ceiling has only 14 characters spare today.
  - `knowledge-base`: §"Discovery Order" numbered list (lines 125-143, ~1,350), leaving ~1,400 room. Lost after compaction: the lookup order; the inbox and runbook rules around it stay.
- Consequences 1: n/a, no existing signature changed.
- Consequences 2: the test relies on `self.skills`; its glob and inventory count were checked.
- Consequences 3: n/a, no new path writes or publishes.
- Consequences 4: external `§` and step pointers (`sup.py:758,806`, `ask`, `execute-plan`, `spec-workflow`, `grilling`, `wayfinder`) still resolve to headings; some now need a second read.
- Consequences 5: n/a, no runtime failure path.
- Consequences 6: a `SKILL.md` of 18,001 characters fails the new test.

Report: docs/_plans/_runs/context-growth/phase-3/review-quality.md