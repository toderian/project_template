Stage: both
One reviewer for this phase: give the spec verdict on the checklist first, then hunt for what breaks. Give each distinct failing case as its own finding.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-4/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are judged at the end of the run, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-4/diff.patch (phase 4 alone: BASE 382ae54 plus the phase 2 and phase 3 diffs → phase worktree)
Earlier diffs (an old version of a file those phases changed is 382ae54 plus them): docs/_plans/_runs/context-growth/phase-2/diff.patch, then docs/_plans/_runs/context-growth/phase-3/diff.patch
Size: docs/_plans/_runs/context-growth/phase-4/size.md
Figures: docs/_plans/_runs/context-growth/phase-4/figures.md (a mechanical search of the worktree for the old and new figures; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-4/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Size: each flagged file or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding.
Judge:
1. The phase 4 checklist of the plan and the brief, item by item.
2. `COORDINATOR_BUDGET` is 170000 and nothing else decides the armed coordinator's budget (hooks, `plugins/agents-core/lib/`, settings, the Codex path; `git config agents.contextBudget` still overrides it).
3. Every text states the same figure, and no sentence derived from the old one is now false: ranges, examples, "about N phases", the handoff rule, the restart figures (the constant's comment and the skill texts give different restart ranges; say whether both are true).
4. The new and edited cases in `plugins/agents-core/hooks/tests/test-hooks.sh` test the boundary for real: for each, what context value its fixture produces, which side of the budget it lands on, what the hook is expected to answer, and whether state left by an earlier case (`.ctx`, the marker, settings) could make it pass or fail for another reason. No stale reference to the renamed `ctx-110.jsonl` fixture remains.
5. The 150,000 budget of other runs is untouched.
6. Nothing else changed.
`test-hooks.sh` has not run for this phase. State which cases (by label) the execution worker must see pass before the commit.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-4/review.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 4: coordinator budget 170,000".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-4/review.md
