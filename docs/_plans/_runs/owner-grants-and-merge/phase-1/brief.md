# Phase 1 brief: one grant store, the owner paths, and the shared matchers

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read these sections in full: "Constraints", "Phase 1",
"Decisions", "Risks". Phases 2-7 are context only; do not implement them.

## Checklist
Every step and every check listed under "### Phase 1" in the plan. The checks are the acceptance
criteria for this phase.

## Orchestrator notes
- Work mode: default-branch on master; autonomy L1 (local edits and checks; no commits, the
  orchestrator commits; no push).
- Scope fence (only these may change):
  - new plugins/agents-core/lib/grants.py
  - plugins/agents-core/lib/at.py (the `at grant` subcommand, including `at grant check hub|owner-only …`
    used later by run-guard and the supervisor)
  - new plugins/agents-core/hooks/owner-grant.sh, plugins/agents-core/hooks/hooks.json
  - scripts/build.py (render_codex_hooks event allowlist) and generated files it rewrites
    (run `python3 scripts/build.py`, never hand-edit a GENERATED file)
  - plugins/agents-core/hooks/run-guard.sh: ONLY the `GRANT` kind added to notify_owner's case
    list, nothing else
  - plugins/agents-core/hooks/block-write-sensitive.sh, plugins/agents-core/hooks/block-dangerous-git.sh
  - plugins/agents-core/lib/sup_guard.py, plugins/agents-core/lib/sup_workers.py,
    plugins/agents-core/lib/run_watch.py (set AGENTS_NO_OWNER_INPUT=1 in the env of every session
    they start or resume)
  - plugins/agents-core/lib/run_guard*.py or the `at run-guard status` / `at sup status` printers,
    only to print grants in force
  - tests: plugins/agents-core/hooks/tests/test-hooks.sh, scripts/tests/test-at.sh, and the build
    test (find where build.py --check is tested; add the hooks.codex.json event check there)
- How owner-grant.sh confirms: print JSON `{"systemMessage": "..."}` on stdout (exit 0), and call
  notify_owner GRANT the same way run-guard.sh does (detached, silent). If reusing notify_owner from
  run-guard.sh is awkward, a small sourced helper is fine, but keep the existing function's
  behaviour unchanged.
- The Codex UserPromptSubmit payload also carries `.prompt`; the same filters apply there.
- A "repo key" already exists for the run guard/supervisor state; reuse the existing helper rather
  than inventing a new one (search lib/ for how per-repo state dirs are keyed).
- Hooks fail open (exit 0, record nothing) on any error. `at grant` and `at grant check` used by the
  merge gate fail closed (non-zero exit, message naming what is missing).
- No downstream project names anywhere (code, tests, comments).
- No new runtime dependencies. Keep it small: target about 450 changed lines, half tests.
- Run the touched tests (test-hooks.sh, test-at.sh, build --check). The orchestrator runs the
  full suite before the commit.
