Status: DONE
1. Blocking, `execute-plan/SKILL.md` lines 179-180. The text now says to end the run normally after closeout and start the next plan in a fresh session. It says `Run: HANDOFF` is for a reached budget only. I did not touch `run-guard.sh`.
2. `references/context-budget.md` line 3. The 110k budget now reads "`at run-guard arm --coordinator` (Codex included)". The `at.py` docstring only says "`--coordinator` marker", so it claims nothing else and is unchanged.
3. `hooks/tests/test-hooks.sh`, in the P4 block. One `jq` check asserts `hooks.json` has a PreToolUse `Agent` matcher whose command is `context-guard.sh pre`.
Numstat this round: `SKILL.md` +2/-2 (net 0), `context-budget.md` +1/-1 (net 0), `test-hooks.sh` +2. Docs net stays +3 across both files against the Shape's +6.
Tests: `python3 scripts/build.py` gave `build: ok`. `bash scripts/tests/run-all.sh` ended `run-all: ok` (`test-at` 855 passed, `test-release` 17 passed).
Not checked: I did not read the new `jq` test's pass line in the log; I rely on the suite ending `run-all: ok`.
Report: docs/_plans/_runs/push-yes-and-context-followups/phase-4/fix-1.md
