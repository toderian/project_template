Stage: spec
Also report quality findings in the diff: clarity, duplication, simplicity.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase 2 worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-2/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-2/diff.patch (BASE 382ae54 → phase 2 worktree)
Size: docs/_plans/_runs/context-growth/phase-2/size.md
Moved text: docs/_plans/_runs/context-growth/phase-2/moved-text.md (a mechanical sentence comparison, old `SKILL.md` against the new files; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-2/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Judge the phase checklist of the plan and the brief item by item. The list must cover:
1. `plugins/agents-core/skills/execute-plan/SKILL.md` is at most 18,000 characters (`wc -m`) and 500 lines, and keeps what the first checklist item names.
2. No rule of the old skill is lost or changed in meaning: start from moved-text.md, then judge each unit listed as not found word for word; check that no heading, list nesting or condition around a moved block changed what it applies to.
3. Step numbers 0 to 8 and sub-steps 5.1 to 5.12 are kept.
4. Each step whose detail moved names its reference by path and says to read it when the step starts and again after a compaction.
5. Every pointer from another file into a step of this skill still resolves (list: item 7 of docs/_plans/_runs/context-growth/replies/aebca495428935da3-1.md; also search `execute-plan` under `plugins/`).
6. The reminder in `plugins/agents-core/hooks/run-guard-remind.sh` is harness-neutral, keeps the literal `agents-core:execute-plan`, says what the checklist asks and makes no claim about what a harness re-attaches.
7. The new cases in `plugins/agents-core/hooks/tests/test-hooks.sh` test what the brief asks and would fail with the old reminder.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-2/review-spec.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 2: `agents-core:execute-plan` fits the re-attach limit and is loaded once".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-2/review-spec.md
