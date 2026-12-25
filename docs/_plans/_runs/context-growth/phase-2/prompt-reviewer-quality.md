Stage: quality
You are the second reviewer of this phase: the spec reviewer judges the checklist, you hunt for what breaks. Give each distinct failing case as its own finding.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase 2 worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-2/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-2/diff.patch (BASE 382ae54 → phase 2 worktree)
Size: docs/_plans/_runs/context-growth/phase-2/size.md
Moved text: docs/_plans/_runs/context-growth/phase-2/moved-text.md (a mechanical sentence comparison, old `SKILL.md` against the new files; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-2/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Size: each flagged file or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding.
Judge:
1. A coordinator that has only the slim `plugins/agents-core/skills/execute-plan/SKILL.md` in context (as after a compaction, references not yet read) still acts correctly. These must never live only in a reference: how a turn may end, what the coordinator may run itself, never bypassing a gate, the order of the steps, when to read which reference. Walk a compaction at each step, 0 to 8 and 5.1 to 5.12, and name the wrong action that could follow.
2. No rule is stated in two places that can drift apart (see the two duplicate sections of moved-text.md).
3. References are one level deep and named by path; a reference that points at another file resolves from its own directory.
4. `AGENTS.md` §"Writing skills" holds: full `plugin:skill` ids, harness-neutral wording.
5. The quality of the change to `plugins/agents-core/hooks/run-guard-remind.sh` and of the new cases in `plugins/agents-core/hooks/tests/test-hooks.sh`, including whether they still pass with the change reverted.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-2/review-quality.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 2: `agents-core:execute-plan` fits the re-attach limit and is loaded once".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-2/review-quality.md
