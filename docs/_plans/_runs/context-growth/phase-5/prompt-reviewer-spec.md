Stage: spec
Also report quality findings in the diff: clarity, duplication, simplicity.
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
Judge the phase checklist of the plan and the brief item by item. The list must cover:
1. The report states which condition let a long reply through before, and the old hook confirms it.
2. The cap numbers and the short form are unchanged.
3. In an armed session and in a dispatch-first session (session file, `agents.dispatch=first`) an over-cap reply of any agent type is saved whole and the subagent is asked once for the short form ending `Saved: <path>`; a type without the `## Status:` contract is not asked for a status line.
4. The second stop always passes. A session that is neither armed nor dispatch-first, a reply under the cap and an input with no agent id are handled as today.
5. `agents-core:subagent-protocol` and `agents-core:dispatch-first` say where the cap applies, in one place each; `subagent-protocol` stays the only definition of the cap.
6. The dispatch-first test is one helper under `hooks/lib/`, used by both hooks; `dispatch-mode.sh` behaves as before; a missing or broken helper degrades as the brief says.
7. Dispatch-first with no armed run saves in the thread-file directory or the fallback the brief names; a failed save passes the reply whole.
8. A reply still over the cap on its second stop is saved whole first, with or without a status line, also after a send-back.
9. The new cases in `plugins/agents-core/hooks/tests/test-hooks.sh` cover the modes the brief lists under '## Test first'.
10. The diff stays inside the brief's scope fence; `SKILL.md` size limits hold.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-5/review-spec.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 5: the reply cap holds for every agent type".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-5/review-spec.md
