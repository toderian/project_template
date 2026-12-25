Stage: both
Task description: fewer forced compactions in long coordinator sessions, through a context profiler, skills that fit the re-attach limit, a higher coordinator budget and capped subagent replies. Find what breaks.
Paths are repo-relative; the dispatch message gives the run root and the code root.
Diff: docs/_plans/_runs/context-growth/final/diff.patch in the run root (base 382ae54 → final tree). The code root holds the final files; read any source file there that you need.
Do not read the plan, `state.md`, any `phase-N/` folder or any review: nothing under `docs/_plans/` except that diff.
Consequence checklist: each item is answered in `## Evidence` as one line, or `n/a: <why>`:
1. every caller of a function whose signature, return values or errors changed;
2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);
3. every newly reachable path: what it writes, publishes, logs;
4. other paths in the same flow that can break the same invariant;
5. failure paths: what is logged or persisted, before or after redaction;
6. each new check or test: name the input that makes it fail for the bug class.
A consequence that breaks an invariant or loses data or evidence is critical.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt; do not run `test-hooks.sh`, `run-all.sh` or the live tests while the dispatch says the machine must stay quiet.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/final/final-review-2.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines. Repo-relative paths only; no name of another repository or project, no session id, no private tool name.
Report: docs/_plans/_runs/context-growth/final/final-review-2.md
