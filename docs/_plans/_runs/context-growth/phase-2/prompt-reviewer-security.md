Surface: a SessionStart hook (`plugins/agents-core/hooks/run-guard-remind.sh`, matchers resume and compact) whose stdout reaches the model, and its test cases in `plugins/agents-core/hooks/tests/test-hooks.sh`. The skill text moves of this phase are not your subject.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase 2 worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-2/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-2/diff.patch (BASE 382ae54 → phase 2 worktree)
Size: docs/_plans/_runs/context-growth/phase-2/size.md
Moved text: docs/_plans/_runs/context-growth/phase-2/moved-text.md (a mechanical sentence comparison, old `SKILL.md` against the new files; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-2/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Audit: what text reaches the hook's output and from where (including what `plugins/agents-core/hooks/lib/run-open.sh` returns from the marker and `state.md`), quoting, any new command execution or file read, and what happens to the session when the hook fails. Separate what this diff adds from what was there before.
Your reply is the audit (it is saved to docs/_plans/_runs/context-growth/phase-2/review-security.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then the detail; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 2: `agents-core:execute-plan` fits the re-attach limit and is loaded once".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-2/review-security.md
