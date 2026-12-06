P4 fix round 1 is packaged for re-review. Nothing is staged, committed or ported.

- **Fix reply:** I took it from the implementer's output file, because `RUN/replies/` held no new file. It is saved as `RUN/phase-4/fix-1.md`. Also written: `findings-1.md` (the three findings and rulings a to d, verbatim), `diff-2.patch`, `diff-fix-1.patch` and `size-fix-1.md`.
- **Files touched:** the fix changed only the three expected files: `execute-plan/SKILL.md`, `context-budget.md` and `test-hooks.sh`. No other file differs from round 0. `interdiff` is not installed, so I diffed against a scratch copy with the round-0 patch applied.
- **Fix size:** +5 -3 in total. That is tests +2, `SKILL.md` +2 -2 and `context-budget.md` +1 -1.
- **New totals:** code net +18 against the +40 limit, and docs net +3 against the +6 limit. Tests are net +27 and generated files +9.
- **New assertion:** `test-hooks.sh` now has a `jq` check that `hooks.json` has a `PreToolUse` entry with matcher `Agent` whose command contains `context-guard.sh pre`. Its line reads `PASS: p4 context: hooks.json wires the PreToolUse Agent matcher to the context guard`. `test-hooks.sh` finished with 1214 passed, 0 failed.
- **Dry check:** `git apply --3way --check` of `diff-2.patch` on the main checkout gave rc 0.
- **State:** `state.md` P4 row is still `reviewing`, attempt 1. I added the fix-1 Note line, with the real numbers in place of "code net +0". The code net is +0 for the fix itself, because only docs and tests changed.

## Status: DONE

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-4/size-fix-1.md