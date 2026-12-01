# Final review fix wave 1 (codex-run-guard)

Source: docs/_plans/_runs/codex-run-guard/final-review.md. Plan: docs/_plans/codex-run-guard.md. HEAD 1e31879.
Fix exactly these; nothing else. Do not commit, push, switch branches or stash; do not start codex/claude/at peer.

1. [I2] `plugins/agents-core/lib/at.py` `_run_guard_context` (~1495-1504): the budget is off only when the
   `autoCompactWindow` value is a positive int (`type(v) is int and v > 0`); `"auto"`, null, strings, 0 do not
   turn it off (keep looking at the next file; .local first, as now). Update the docstring. Add a
   `scripts/tests/test-at.sh` case: `{"autoCompactWindow": "auto"}` keeps the 150k budget (exit 1 on a big transcript).
2. [M3] `plugins/agents-core/hooks/context-guard.sh` post path (~67): when the re-check exits 0 (under budget,
   budget off or unknown), remove `${MARKER}.ctx` if present and exit 0 with no note — same as `pre`. Keep rc 125
   (no at / no transcript) exiting 0 without touching `.ctx`; keep a timeout (124) repeating the old note.
   Update the header comment ("The note comes again after every later commit while .ctx exists" no longer holds
   once the context is back under budget). Add a `plugins/agents-core/hooks/tests/test-hooks.sh` case: `.ctx`
   present, post `git commit` with a transcript under budget → rc 0, no note, `.ctx` gone. Fix any existing case
   that relied on the note repeating after an under-budget commit (e.g. "the note repeats after a later commit
   while .ctx exists" uses ctx-small.jsonl: use a big transcript there instead, or reword to the new behaviour).
3. [I1] `plugins/agents-core/skills/execute-plan/references/runtime-codex.md` §Hooks (lines ~51-56): replace the
   last two sentences of the run-guard paragraph so they match the code: the budget rule is the same as in
   Claude and reads the repo's `.claude/settings*.json`; in a seeded checkout `autoCompactWindow` is set, so there is
   no budget stop and Codex compacts on its own (its window: `model_auto_compact_token_limit` in
   `~/.codex/config.toml`, not written by `at init`); set `git config agents.contextBudget <n>` for the
   `Run: HANDOFF` stop. ≤ 5 lines. Also `CHANGELOG.md` Unreleased: in the autocompact bullet say "a positive
   `autoCompactWindow`".

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`, `bash scripts/tests/test-at.sh`.
Report shape: `## Test plan` first, then `## Status:`, `## Summary`, files changed, deviations.
Scope fence: plugins/agents-core/lib/at.py, plugins/agents-core/hooks/context-guard.sh,
plugins/agents-core/hooks/tests/test-hooks.sh, scripts/tests/test-at.sh,
plugins/agents-core/skills/execute-plan/references/runtime-codex.md, CHANGELOG.md.
