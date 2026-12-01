# Phase 2 brief: context budget from a Codex rollout, docs

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI), checkout
/home/vi/work/vitalii/repos/project_template, branch master. Plan: docs/_plans/codex-run-guard.md.
Read "Why + scope", "### Phase 2" and "Critique history" (fixes 3 and 5) in full: they are the spec.
Phase 1 is committed (15dc278): the run guard arms in Codex from `CODEX_SESSION_ID`, and `--watch` is
refused there. Phase 3 (autocompact) is context only: do not change the budget default or `pre`.
The live facts in the plan were already probed; do not re-probe them, and do not start `codex exec`,
`claude -p` or `at peer run` yourself.

## This phase

Checklist:
- [ ] `plugins/agents-core/lib/sup_digest.py` `last_context` (~346): when a line is a Codex rollout
      `{"type":"event_msg","payload":{"type":"token_count","info":{...}}}`, return
      `info.last_token_usage.input_tokens` (an int; it already includes cached tokens). A `token_count`
      line whose `info` is null is skipped (keep reading backwards). Claude parsing stays the same; the
      backwards block reading stays. Fix the docstring (it says a Codex rollout gives None). ≤ 25 lines.
- [ ] Fixture `scripts/tests/fixtures/transcripts/codex-rollout.jsonl`: reuse it; add one
      `token_count` line with `"info":null` after the real one (so the reader must skip it). Keep ≤ 10 lines.
      Check other tests that read this fixture still pass.
- [ ] `scripts/tests/test_sup_digest.py:~220`: the rollout now gives 240000-style value — assert the
      fixture's `last_token_usage.input_tokens` (read the fixture for the number), not None. Add a rollout with
      no `token_count` line (or only `info: null`) → None.
- [ ] `plugins/agents-core/hooks/tests/test-hooks.sh:~1262`: the case "an unknown transcript (Codex
      rollout) fails open" flips: with the rollout past the budget, `post` on `git commit` writes `.ctx`
      and gives the note; then `pre` refuses `at task brief` (rc=2). Use a rollout past 150000 (the
      fixture, or a temp copy with a bigger number if the fixture is under the budget). Keep the existing
      sequence of other cases working (the .ctx file is shared state between cases; clear it where needed).
- [ ] `plugins/agents-core/hooks/context-guard.sh` header comment (lines ~12-14): drop "a transcript in
      an unknown format (a Codex rollout)" from the fail-open list; say it reads a Claude transcript or a
      Codex rollout. Comment only, no logic change.
- [ ] `plugins/agents-core/skills/execute-plan/references/runtime-codex.md` §Hooks (lines 51-52): replace
      "`at run-guard arm` exits 3 here … never on `Run: HANDOFF`" with: the run guard and the context budget
      work in Codex once the hooks are trusted; `--watch` is not supported (arm without it); past the
      budget the run ends on `Run: HANDOFF` as in Claude. ≤ 4 lines.
- [ ] `CHANGELOG.md` under "## Unreleased": one bullet (the context budget reads a Codex rollout; the run
      guard docs no longer say it exits 3 in Codex).

Acceptance:
- `at run-guard context --transcript <codex rollout>` exits 1 past the budget and 0 under it
  (check by hand with `plugins/agents-core/bin/at` and a temp rollout; put the commands in the Test plan).
- The docs no longer say the run guard exits 3 in Codex.

## Scope fence

May edit: plugins/agents-core/lib/sup_digest.py, scripts/tests/test_sup_digest.py,
scripts/tests/fixtures/transcripts/codex-rollout.jsonl, plugins/agents-core/hooks/context-guard.sh
(header comment only), plugins/agents-core/hooks/tests/test-hooks.sh,
plugins/agents-core/skills/execute-plan/references/runtime-codex.md, CHANGELOG.md. Nothing else.
Do not commit, push, switch branches or stash.

## Checks you run

`python3 -m unittest scripts/tests/test_sup_digest.py` (or `python3 -m unittest discover -s scripts/tests
-p 'test_sup_digest.py'`), `bash plugins/agents-core/hooks/tests/test-hooks.sh` if it finishes in two
minutes, and any other test that reads `codex-rollout.jsonl` (grep for it). The orchestrator runs `run-all.sh`.

## Report

Implementer report shape: `## Test plan` first (commands and results), then `## Status: DONE |
DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, `## Summary`, files changed, deviations.

## Orchestrator notes

Work mode default-branch, autonomy L1. Interface from phase 1: `lease.session_id()` /
`lease.session_source()`; nothing in this phase needs them. No `Ruling:` lines bear on this phase.
