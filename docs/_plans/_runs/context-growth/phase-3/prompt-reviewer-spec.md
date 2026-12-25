Stage: spec
Also report quality findings in the diff: clarity, duplication, simplicity.
Paths are repo-relative. Read run-directory files and old versions of changed files in the main checkout, new versions in the phase worktree; the dispatch message gives both roots.
Brief: docs/_plans/_runs/context-growth/phase-3/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are judged at the end of the run, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-3/diff.patch (phase 3 alone: BASE 382ae54 plus the phase 2 diff → phase worktree)
Size: docs/_plans/_runs/context-growth/phase-3/size.md
Moved text: docs/_plans/_runs/context-growth/phase-3/moved-text.md (a mechanical sentence comparison, old `SKILL.md` against the new files; an aid, not proof)
Implementer report: docs/_plans/_runs/context-growth/phase-3/report.md — treat its claims as unverified.
An old version of a file that phase 2 also changed is not at 382ae54; phase 3 changed none of the phase 2 files.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh` or `run-all.sh` while the dispatch says the machine must stay quiet.
Judge the phase checklist of the plan and the brief item by item. The list must cover:
1. The new check in `scripts/tests/test_codex_compat.py`: the limit is 18,000 characters, it fails on an oversize `SKILL.md` under `plugins/`, its message names the file and its size, and the failing case is a real test (an oversize skill written to a temporary directory; it would fail if the check were removed or weakened).
2. The bullet in `AGENTS.md` §"Writing skills" states the same limit and the reason.
3. Every `SKILL.md` in the repository is under the limit (measure all of them, not only the three).
4. No rule of the three old skills (`agents-core:unattended-run`, `agents-core:subagent-protocol`, `agents-tasks:knowledge-base`) is lost or changed in meaning: start from moved-text.md, then check that no heading, list nesting or condition around a moved block changed what it applies to.
5. Every pointer from another file into a heading or step of the three skills still resolves (search each skill name under `plugins/` and `scripts/`; a pointer can wrap over two lines; the brief lists the known ones). A pointer to text that moved to a reference counts.
6. Each new reference is named by path at the place in `SKILL.md` that needs it, with when to read it.
7. The report lists each move and deletion, and the diff matches that list.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-3/review-spec.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 3: a size limit for every skill".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-3/review-spec.md
