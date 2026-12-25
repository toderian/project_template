Stage: quality
You are the second reviewer of this phase: the spec reviewer judges the checklist, you hunt for what breaks. Give each distinct failing case as its own finding.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase 5 worktree; the dispatch message gives both roots. The worktree stacks phases 2 to 5: this review covers only the phase 5 diff.
Brief: docs/_plans/_runs/context-growth/phase-5/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-5/diff.patch (BASE 382ae54 + phases 2 to 4 → phase 5 worktree)
Size: docs/_plans/_runs/context-growth/phase-5/size.md
Implementer report: docs/_plans/_runs/context-growth/phase-5/report.md — treat its claims as unverified.
Changed files, read as they are now in the phase 5 worktree: plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/hooks/dispatch-mode.sh, plugins/agents-core/hooks/lib/dispatch-on.sh (new), plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/skills/subagent-protocol/SKILL.md, plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md, plugins/agents-core/skills/dispatch-first/SKILL.md.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Settled by the coordinator, do not report these as findings:
1. The cap keeps applying in an armed run whose rows are all done.
2. The shared helper under `plugins/agents-core/hooks/lib/` takes over the environment exits of `dispatch-mode.sh`; both hooks decide only through it.
3. Save location as the brief reads it: a dispatch-first session saves to the git-ignored `.local/threads/`, an armed run to its run directory's `replies/`.
4. On any save failure the whole reply passes and the hook exits 0.
5. Nothing changes in a session that is neither armed nor dispatch-first.
Size: each flagged file or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding.
Judge:
1. The three hook files: correctness in each session mode (armed, dispatch-first, neither, both) and for each agent kind (role card, empty type, unlisted type), on the first and the second stop.
2. The save-failure path: a reply is never lost, never refused when it could not be saved.
3. Logic duplicated between the two hooks and the helper.
4. The new cases in `plugins/agents-core/hooks/tests/test-hooks.sh`: find any that would still pass with the feature removed, and missing cases that would hide a break.
5. The skill text (`subagent-protocol/SKILL.md`, its `references/dispatch-details.md`, `dispatch-first/SKILL.md`): no rule stated in two places, each entry in `SKILL.md` is true when read alone, `AGENTS.md` §"Writing skills" holds.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-5/review-quality.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 5: the reply cap holds for every agent type".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-5/review-quality.md
