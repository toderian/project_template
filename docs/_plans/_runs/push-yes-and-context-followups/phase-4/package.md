# P4 package

- Worktree: .claude/worktrees/p4, HEAD 5c65b3e (contains P3 commits; predates P2 19c35e3/24e14bc). Diff uncommitted.
- Files (9): hooks/context-guard.sh, hooks/hooks.json, hooks/hooks.codex.json (generated), hooks/tests/test-hooks.sh, lib/at.py, lib/context_doctor.py, skills/execute-plan/SKILL.md, skills/execute-plan/references/context-budget.md, scripts/tests/test-codex-live.sh (all under plugins/agents-core except the last).
- Size (size.md): code net +18, docs net +3 (gross +11), tests net +25, generated +9. Flagged: docs add 11 lines gross against Shape +6; net +3 within.
- Implementer checks: `bash scripts/tests/run-all.sh` ends `run-all: ok`; new tests for the 110k budget under autoCompactWindow, the unarmed case, `at sup` and explicit config. Not checked: a live Claude session firing the `Agent` matcher; A6 beyond adding `reviewing` to the in-flight set.
- Dry check: `git apply --3way --check` against master 24e14bc, rc=0, all 9 files clean, no conflict.

Open questions for the reviewer:
1. test-codex-live.sh numbers changed outside the Shape; accept?
2. The guard keys off `meta coordinator on`, so an armed Codex coordinator also gets 110k; intended?
3. `Run: HANDOFF` passes only while `.ctx` exists; the closeout text can be sent back if the session is under budget and nothing wrote `.ctx`.
4. No CHANGELOG line (no unreleased section; release owns the heading).
