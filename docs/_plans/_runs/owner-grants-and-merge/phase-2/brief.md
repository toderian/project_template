# Phase 2 brief: `at pr merge`, `at pr stack`, `at pr status`, hub auto-merge, raw merge fenced

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read in full: "Goal", "Constraints", "Phase 2",
"Decisions" (D2, D3, D4, D4a, D6, D7), "Risks". Phase 1 is done (commit 4388457): read
plugins/agents-core/lib/grants.py and `at grant` in at.py for the interfaces you build on.
Phases 3-7 are context only.

## Checklist
Every step and every check under "### Phase 2" in the plan.

## Orchestrator notes
- Work mode default-branch on master; autonomy L1 (edit and test only; no commit, no push).
- Scope fence:
  - plugins/agents-core/lib/at.py (the `at pr` subcommands; put the logic in a new
    plugins/agents-core/lib/pr_merge.py if at.py would grow by more than ~60 lines)
  - plugins/agents-core/lib/peer.py (`stamp_ok`, a Python reader of the push gate's patch-id stamp;
    read block-dangerous-git.sh `require_review` for the existing format, do not change the format)
  - plugins/agents-core/lib/grants.py (only if a helper is needed, e.g. a lookup by ledger repo)
  - plugins/agents-core/hooks/block-dangerous-git.sh (the raw `gh pr merge` / `gh api …/merge` fence)
  - plugins/agents-core/hooks/lib/run-open.sh (`run_guard_armed <session>`)
  - plugins/agents-core/hooks/run-guard.sh: ONLY add the `MERGE` kind to notify_owner's case list
    if `at pr merge` reuses it; prefer calling `at notify` directly from Python with an event key
    `merge-<hash of the PR url>` so each PR notifies once
  - plugins/agents-core/seed/settings.json (allow `Bash(at pr merge:*)`, `Bash(at pr stack:*)`,
    `Bash(at pr status:*)`; keep the existing `gh pr merge` ask rule)
  - plugins/agents-core/skills/git-discipline/references/autonomy-levels.md,
    plugins/agents-core/skills/git-discipline/SKILL.md
  - plugins/agents-core/skills/execute-plan/SKILL.md (step 2 "No level authorizes merge" sentence,
    closeout step; keep edits short, the file has a size budget)
  - plugins/agents-tasks/skills/complete-task/SKILL.md (closeout merges the hub PR; pending code
    merges keep the task as `Status: awaiting merge`)
  - tests: scripts/tests/test-at.sh (stub `gh` on PATH), plugins/agents-core/hooks/tests/test-hooks.sh
  - if the seed settings change needs a test or build update, the file that checks it
- Carried from Phase 1 reviews:
  - The merge gate looks up grants under the LEDGER repo's key (the checkout holding
    `docs/tasks_manager/` or the plan's `_runs/`, i.e. where `state.md` lives), never the PR repo's
    key. A session in a code repo cannot record a grant there (Phase 1 scope rule).
  - Every time `at pr merge` uses a merge grant to merge a code PR, it notifies the owner
    (`merged <url> under grant <scope>`), so a forged grant is noticed.
- `gh` is always stubbed in tests; no network. The command must fail closed when `gh` is missing,
  unauthenticated, or returns unparseable JSON.
- `at pr stack --rebase` force-pushes only the run's own stacked branch, with
  `--force-with-lease`; it must refuse any other branch (default, integration, protected, or a
  branch not recorded in a `Merge pending:`/stack line of this run). It must go through the existing
  push gate (do not bypass block-dangerous-git.sh); if the gate would block it, report what config
  the gate needs instead of routing around it.
- Never write downstream project names. Stdlib only. Target about 550 changed lines, half tests.
- Run the touched tests (test-at.sh, test-hooks.sh, and any unit test of a touched lib file).
