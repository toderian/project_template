# Phase 3 brief: autocompact instead of handoff

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI), checkout
/home/vi/work/vitalii/repos/project_template, branch master. Plan: docs/_plans/codex-run-guard.md.
Read "Why + scope" and "### Phase 3" in full: it is the spec. Phases 1-2 are committed: the run guard
arms in Codex, and `sup_digest.last_context` reads a Claude transcript or a Codex rollout.
Do not start `codex exec`, `claude -p` or `at peer run` yourself.

Today: `_run_guard_context` (`plugins/agents-core/lib/at.py` ~1481) uses `git config agents.contextBudget`,
default `CONTEXT_BUDGET = 150000` (~1478). The seed `.claude/settings.json` sets `"autoCompactWindow": 300000`,
so the 150k budget always trips first and the run stops on `Run: HANDOFF`. `context-guard.sh pre` refuses a
brief while `<guard dir>/<session>.ctx` exists, even after `/compact` lowered the context.

## This phase

Checklist:
- [ ] `_run_guard_context`: when `git config agents.contextBudget` is unset (no value) and the session
      repo's `.claude/settings.local.json` or `.claude/settings.json` has an `autoCompactWindow` key (any
      value), the budget is 0 (off). "Session repo" = `git rev-parse --show-toplevel` from the cwd (the hook
      already cds to the payload cwd); a missing/unparseable file counts as no key. An explicit
      `agents.contextBudget` (including 150000) wins. Without the key, the 150k default stays. Update the
      docstring. ≤ 20 lines.
- [ ] `plugins/agents-core/hooks/context-guard.sh` `pre`: while `.ctx` exists and the command opens a brief
      (the existing match), run `at run-guard context --session … --transcript …` the same way `post` does
      (same cwd, same `timeout 10`). Exit 0 → remove `.ctx`, exit 0 (brief allowed). Exit 1 with a number →
      rewrite `.ctx` with it, refuse as today (exit 2, note on stderr). Any other result (at missing, no
      transcript, timeout) → refuse as today with the old `.ctx` number (fail closed only while .ctx already
      exists, as now). Factor the shared transcript/cwd/at lookup if it keeps the file shorter. Update the
      header comment. ≤ 12 lines net.
- [ ] Note text (`note()` in context-guard.sh): offer `/compact` as an alternative, e.g. "… end the turn on
      `Run: HANDOFF` (or run `/compact`, then re-read state.md and continue)." Keep it one sentence-pair;
      update every test that asserts `CTX_TEXT`.
- [ ] Tests:
  - `scripts/tests/test-at.sh` (near the existing `run-guard context` tests; grep `run-guard context`):
    budget off when the repo's `.claude/settings.json` has `autoCompactWindow` and no `contextBudget` (a big
    transcript exits 0); on with an explicit `git config agents.contextBudget 150000` (exits 1). Also
    `.claude/settings.local.json` alone turns it off.
  - `plugins/agents-core/hooks/tests/test-hooks.sh` (context-guard section ~1250): with `.ctx` present,
    `pre` on `at task brief` with a transcript under budget → rc=0 and `.ctx` deleted; over budget → rc=2
    and `.ctx` rewritten. Note: the hook test repo (`${WORKDIR}`) must not have an `autoCompactWindow`
    settings file, or the budget is off; check existing cases still pass.
- [ ] Docs:
  - `plugins/agents-core/skills/execute-plan/SKILL.md` step 5 "Context budget" (~221): where the repo sets
    `autoCompactWindow` and no `agents.contextBudget`, the harness compacts and there is no budget stop;
    after a compaction, re-read `state.md` before the next row. HANDOFF is the path when
    `agents.contextBudget` is set explicitly. Net ≤ 6 lines; SKILL.md must stay ≤ 500 lines.
  - `plugins/agents-core/skills/execute-plan/references/run-state.md` ~111: the default (150000) applies
    only without `autoCompactWindow`; `pre` re-checks and clears `.ctx` once the context is under the budget.
  - `README.md` §autoCompactWindow (~130): one sentence: with this key and no `agents.contextBudget`, the
    run guard has no context budget; set `git config agents.contextBudget <n>` to get the handoff stop.
  - `plugins/agents-core/skills/execute-plan/references/runtime-codex.md` §Hooks: Codex compacts by
    `model_auto_compact_token_limit` in `~/.codex/config.toml` (not written by `at init`); the budget off/on
    rule reads only `.claude/settings*.json`, so in a Codex-only checkout set one of them or `agents.contextBudget`.
    ≤ 3 lines.
  - `CHANGELOG.md` under "## Unreleased": one bullet.

Acceptance:
- In a checkout whose `.claude/settings.json` has `autoCompactWindow` and no `agents.contextBudget`, an armed
  run past 150k gets no note and no `.ctx` (`at run-guard context` exits 0).
- With `git config agents.contextBudget 150000`, the note appears as today.
- After the context drops under that budget, `at task brief` is allowed with no re-arm, and `.ctx` is gone.

## Scope fence

May edit: plugins/agents-core/lib/at.py, plugins/agents-core/hooks/context-guard.sh,
scripts/tests/test-at.sh, plugins/agents-core/hooks/tests/test-hooks.sh,
plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/run-state.md,
plugins/agents-core/skills/execute-plan/references/runtime-codex.md, README.md, CHANGELOG.md. Nothing else.
Do not commit, push, switch branches or stash.

## Checks you run

`bash plugins/agents-core/hooks/tests/test-hooks.sh`; `bash scripts/tests/test-at.sh` if it finishes in a few
minutes (else run the relevant part and name it). The orchestrator runs `run-all.sh`.

## Report

Implementer report shape: `## Test plan` first (commands and results), then `## Status: DONE |
DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, `## Summary`, files changed, deviations.

## Orchestrator notes

Work mode default-branch, autonomy L1. Interface: `sup_digest.last_context(path) -> int | None` reads both
formats. Ruling (phase 1, sec M4): a hand-started Codex inside a Claude session runs under the Claude id —
accepted. Out of scope: the 300k window value, `sup_watch.CONTEXT_BUDGET`, writing `.codex/config.toml`.
