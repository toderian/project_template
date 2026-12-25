Surface: hook scripts that run on SubagentStop and on prompts: the new helper `plugins/agents-core/hooks/lib/dispatch-on.sh`, `plugins/agents-core/hooks/require-subagent-status.sh` and `plugins/agents-core/hooks/dispatch-mode.sh`, plus their test cases. The skill text of this phase is not your subject.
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
Audit:
1. Values from the hook's JSON input and from a subagent's reply used as file names or paths: an id with `/` or `..` must be refused.
2. Unquoted expansions, any `eval`, JSON built without `jq`.
3. Symlinks or a race in the save directory, including what a checkout's own files and git config can make the hook do.
4. What a hostile reply text can do to the saved file or to the message the hook prints.
5. The environment and entrypoint exits, and the fail-open path: does it open more than the reply itself.
Separate what this diff adds from what was there before.
Your reply is the audit (it is saved to docs/_plans/_runs/context-growth/phase-5/review-security.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then the detail; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 5: the reply cap holds for every agent type".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-5/review-security.md
