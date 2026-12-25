Stage: both
You are the final reviewer in place of the peer. Judge the whole change, with the simplicity judgement in the same pass.
Paths are repo-relative. Read run-directory files in the run root and source files in the code root; the dispatch message gives both roots.
Goal: fewer forced compactions in long coordinator sessions, through a context profiler, skills that fit the re-attach limit, a higher coordinator budget and capped subagent replies.
Read: the plan docs/_plans/context-growth.md, the `Decision:` and `Ruling:` lines of docs/_plans/_runs/context-growth/state.md (they are decisions, not defects), docs/_plans/_runs/context-growth/final/diff.patch (382ae54 → final tree), docs/_plans/_runs/context-growth/final/size.md, and the files in the code root.
Judge the whole change against acceptance criteria A1 to A7 of the plan, and look for what per-phase reviews cannot see:
1. a rule moved by phase 2 or 3 and changed again by phase 4 or 5;
2. a figure that differs between code, tests, skills, `README.md` and `CHANGELOG.md`;
3. references that point at moved text;
4. the 18,000-character limit against every `SKILL.md` under `plugins/`;
5. dead code or text left by a fix round.
Simplicity: what can be removed or merged without losing a criterion; unexplained growth is a finding.
Follow-ups already filed in docs/_plans/_runs/context-growth/phase-N/followups.md (N = 1 to 6) are not findings.
Consequence checklist: each item is answered in `## Evidence` as one line, or `n/a: <why>`:
1. every caller of a function whose signature, return values or errors changed;
2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);
3. every newly reachable path: what it writes, publishes, logs;
4. other paths in the same flow that can break the same invariant;
5. failure paths: what is logged or persisted, before or after redaction;
6. each new check or test: name the input that makes it fail for the bug class.
A consequence that breaks an invariant or loses data or evidence is critical.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh`, `run-all.sh` or the live tests while the dispatch says the machine must stay quiet.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/final/final-review-1.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines. Repo-relative paths only; no name of another repository or project, no session id, no private tool name.
Report: docs/_plans/_runs/context-growth/final/final-review-1.md
