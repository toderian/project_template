## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] plugins/agents-core/hooks/run-guard.sh:276 — the conflict exclusion only matches whitespace (`merge[[:space:]]+conflict`). So `Run: BLOCKED merge-conflict in lib/x.py` still hits the merge branch and gets the wrong `at pr stack` hint. That one stop is sent back with the wrong hint, nothing more. Fix: use `[[:space:]-]+conflict`.
2. [M] plugins/agents-core/hooks/tests/test-hooks.sh, test "once the PR is merged the task still needs its closeout" — it checks only `exit=2`. It never asserts the "final validation, final review and closeout remain" line. The merged case could drop into a different send-back branch and the test would still pass.

## Evidence
- Item 1, fixed. lib/run-open.sh:30-35 (`awaiting_merge_only`) and :45-51 handle it. The task is finished only when all four hold: no open row, state.md exists, an `Awaiting merge:` line in the task file (read capped), and at least one pending PR url. If any is missing, the branch at :53-54 still sends the task back to closeout. That covers a normal finished task, the PR-already-merged case and the no-`Awaiting merge:`-line case, and each of those has a test. SessionStart (run-guard-remind.sh:15) and Stop (run-guard.sh:150) both call `run_guard_open`, so they agree by construction. The remind hook has no test of its own for this case, as the fix report says. The docs agree with each other: execute-plan SKILL.md:399-400 and run-state.md:146-148.
- Item 2, fixed. `DEFAULT_OWNER_ONLY` is at run-guard.sh:221 and is used at :246 when the task has the section but no line, or only a grant record. Test: the sess-granted deploy stop is let through.
- Item 3, fixed. The order at :275-287 is merge word, then owner-only match, then PR url, then strict send-back. There are tests for a url inside an owner-only item and for a code-repo merge item.
- Item 4, fixed, with the hyphen gap in finding 1. The negative test (`owner: merge conflict…`) would fail on the old pattern.
- Item 5, fixed. strict_scan runs before the send-back text (:344), and the form switches at :362-366. There are tests for the strict form, for a missing Run: line, and for a run that is not strict.
- Item 6, fixed. Both cap-loop calls run under `env -u AGENTS_SUPERVISOR`.
- Item 7, fixed. The 300-character cap is at :258 and fail-open is limited to `0|124|127` at :262. A fake `at` that exits 3 is sent back. The over-300 test would match without the cap, so it really tests the cap.
- Item 8, fixed. `read_capped` (run-open.sh:19) checks `-f` and `-r` and reads at most `head -c 1048576`. It is used for the task file, the plan, the `task_file:` frontmatter, the merge state files and the `Awaiting merge:` check. There is a FIFO test. `first_open_row` still reads state files directly, as the fix report says; it is guarded by `[ -f ]`.
- Item 9, fixed. The filter is the grep at run-open.sh:28. The `file://` and `?x=1` tokens are dropped.
- Item 10, fixed. Tests cover the fake `at` `grant show` sleep: it fails open, and it finishes within 9 s.
- Ruling F1/F2: the Risks bullet is in the plan at line 471. Not re-raised.
- Suite: `test-hooks.sh` gave `Summary: 610 passed, 0 failed.` (rc 0).
- Consequences 1: `run_guard_open` keeps its output contract. Its callers are run-guard.sh, run-guard-remind.sh, and block-dangerous-git.sh through `run_guard_armed`, which does not call it.
- Consequences 2: `pending_merge_urls` returns grep's exit 1 when there are no urls. `pending_merges` is called in `$( )`, and run-guard.sh has no `set -e`, so that cannot abort the hook.
- Consequences 3: the new DONE path writes `.status` DONE and the notification title or body, and only filtered PR urls reach either. Once DONE, the marker is inactive (run-guard.sh:59), so the raw-merge fence lifts. This is the same as for state targets in the previous phase.
- Consequences 4: an agent could write `Awaiting merge:` early to end the run. That falls in the same-uid nudge residual already ruled on (F1/F2), so it is not raised.
- Consequences 5: when `at` fails, its stderr is dropped (`at_bounded`), and the status text is the declared reason as before.
- Consequences 6: each new test fails on the pre-fix code. I checked the conflict, cap, exit-3, order and awaiting tests specifically.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-3/re-review-1.md