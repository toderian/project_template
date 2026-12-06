Verdict: PASS

Status: DONE. Findings: 0 blocking. I read the five named inputs plus `context-guard.sh`, `test-hooks.sh` and `guard_budget`. I did not run anything.

1. Codex follows the pre-P4 rule. The Codex hook commands in `hooks.codex.json` now end in ` codex`. `context-guard.sh:21` exports `AGENTS_CODEX=1`, and `at.py:1693` passes `coordinator=False` when it is set. `guard_budget` then falls through to the window check, so a positive `autoCompactWindow` gives no budget. The env var reaches `at run-guard context` (`context-guard.sh:49`), which is a plain child of the hook with no env scrub. `build.py` appends the word for every Codex `context-guard.sh` hook, so the generated file stays in step.
2. Claude keeps the 110k default. `hooks.json` is unchanged, so no `codex` word and `AGENTS_CODEX` stays unset. The existing tests "coordinator over 110k is refused although autoCompactWindow is set" and "implementer dispatch that opens a phase is refused" cover this.
3. The new test is real. Its input is a marker with `meta coordinator on`, a 120k transcript, `autoCompactWindow` 300000, and `pre codex` on `at task phase start GRD-001 2`. Without the fix, `guard_budget` returns the 110k coordinator budget and the hook exits rc=2. The test expects rc=0.
4. No new critical regression. `checks-repair-1.md` reports `build --check` ok and `run-all` ok (test-at 855/0, test-release 39/0).
5. [non-blocking, minor] `at.py:1693` `AGENTS_CODEX` is a hidden env-var channel that `at` reads. A hook command word is more explicit. The tradeoff is named in the `context-guard.sh:21` comment, and the size is net +5 code.
6. The earlier [I] finding is resolved. Codex now matches the plan's "Codex … keep the current rule", and `context-budget.md` says "on Claude Code".

Report: docs/_plans/_runs/push-yes-and-context-followups/final/re-review-1.md