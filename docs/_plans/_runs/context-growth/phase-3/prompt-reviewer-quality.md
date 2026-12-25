Stage: quality
You are the second reviewer of this phase: the spec reviewer judges the checklist, you hunt for what breaks. Give each distinct failing case as its own finding.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-3/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are judged at the end of the run, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-3/diff.patch (phase 3 alone: BASE 382ae54 plus the phase 2 diff → phase worktree)
Size: docs/_plans/_runs/context-growth/phase-3/size.md
Moved text: docs/_plans/_runs/context-growth/phase-3/moved-text.md (a mechanical sentence comparison, old `SKILL.md` against the new files; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-3/report.md — treat its claims as unverified.
An old version of a file that phase 2 also changed is not at 382ae54; phase 3 changed none of the phase 2 files.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Size: each flagged file or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding.
Judge:
1. Each new summary or pointer line in the three `SKILL.md` files (listed per skill in moved-text.md): true when read alone, never broader than the old rule, and every condition kept in the line itself (`only`, `never`, `unless`, a named exception, who decides). A reader has only `SKILL.md` after a compaction: name the wrong action each weak line could cause.
2. A rule that limits what an agent may do or decide without the owner, or that a hook enforces, stays in `SKILL.md`: in `agents-core:subagent-protocol` the status vocabulary, the report contract, the fix-loop cap and the `Ruling:` format; in `agents-core:unattended-run` the decision classes and the default decisions. Check the moved blocks for others.
3. No rule is stated in full in two places.
4. References are one level deep and named by path; a reference that points at another file resolves from its own directory.
5. `AGENTS.md` §"Writing skills" holds: full `plugin:skill` ids, harness-neutral wording, context pointers that say when to read.
6. The quality of the new test in `scripts/tests/test_codex_compat.py`: what it misses (which files it scans, characters against bytes, the boundary) and whether it would still pass with the check broken.
7. The three files sit 230 to 514 characters under the limit, and a later phase of this plan must add a few lines to `agents-core:subagent-protocol`. Answer with a number: for each of the three files, which block could move out word for word to leave about 1,500 characters of room (name the block, its size in characters and the room left), and whether anything is lost by moving it. This answer is part of the report even when it is not a finding.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-3/review-quality.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 3: a size limit for every skill".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-3/review-quality.md
