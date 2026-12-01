All 10 fix items and the three rulings are in place. The touched test files pass: `test-at.sh` 588 passed, 0 failed, and `test_sup_workers.py` OK. The one open point is item 4: a strict tick still gets no hub-merge sentence, as the finding allowed.

## Fix items

1. **One parser for `Merge pending:` (I1/I3): done.**
   - New pure helper `pr_merge.parse_pending(text) -> {url: branch}`. It keeps a line only when the URL fullmatches `URL`, the branch passes `plain_branch`, and the URL has no `Merged:` line.
   - Both `Run.pending` and `sup_workers.pending_merges` now use it, so `stack_hint` only ever puts validated tokens into the child prompt.
   - `pr_merge.URL` was too loose: `[^/\s]` let `$(...)` through. It now allows only the characters of GitHub names.
   - Tests: test-at.sh "parse_pending: a line with no branch, an injected url or branch, and a merged PR are ignored"; test_sup_workers `test_an_injected_url_or_branch_never_reaches_the_prompt_nor_frees_the_child`.
2. **Hub fallback (quality I1): done.** `pending_merges` reads the worker worktree's `state.md` first, then `<hub>/docs/tasks_manager/_runs/<ID>/state.md`. Test: `test_once_the_worktree_is_gone_the_hint_reads_the_hubs_run_state`.
3. **`Owner only:` from the parent (quality I2): done.** `owner_only_line` now uses `sup.unattended`, so a child inherits its parent's section. It falls back to `DEFAULT_OWNER_ONLY` only when neither has a line, and an unreadable file also gets the default. Tests: "levels: a child escalates an item of its parent's Owner only: line", "... and the default line does not apply when the parent has one".
4. **Tick hub merge names `--state` (spec I1): done.**
   - `LEVEL_RULES` now says `at pr merge <PR-URL> --task <TASK> --state <hub>/docs/tasks_manager/_runs/<TASK>/state.md`, with the real hub path filled in by `_prompt`.
   - Strict is left alone: adding the sentence there would change today's prompt. This is marked with a `simplicity:` comment in `_prompt`.
   - Test: "levels: the tick's hub merge names the run's state.md, so it works from the conf dir".
5. **`--state` bound to `--task` (security M2): done.** `pr_merge.Run` refuses a `--state` under `_runs/<X>/` when X differs from `--task`. Tests: "pr merge: a --state of another task's run is refused", "... with exit 1".
6. **No `.` or `..` in the URL (security M3): done.** Both `pr_merge.URL` and the guard's `pr-url` class (a commented copy) refuse `.` and `..` as owner or repo. Tests: "pr merge: a .. owner is not a PR url"; the guard table test now checks 7 commands (2 allowed, 5 denied, including `/../` and `/./`).
7. **`--wait-max` cap (security M4): done.** A value above 3600 is a usage error (exit 2). Test: "pr merge: --wait-max above 3600 is a usage error".
8. **Merge-word order (quality M4): done.**
   - Order is now: the default line's "code-repo merge" item is refused first, then data-loss, then the `Owner only:` match, and only then the general merge-word refusal.
   - So an `Owner only:` item that starts with "merge" still escalates, and the default "code-repo merge (unless granted)" item never does.
   - Test: "levels: at decide an Owner only: item that starts with merge still escalates".
9. **Strict prompt equality (quality M5): done.** Test: "levels: the strict tick prompt equals today's join (TICK_RULES, events with no level keys)".
10. **Extra tests (quality M6): done.**
    - "levels: at full a merge is refused"
    - "levels: at decide a data-loss item is escalated"
    - a `Merge pending:` line with no branch is covered by the parse_pending test in item 1.

## Rulings

- **Security M5:** no code change. It stays a known risk, as ruled: a tick's answer carries its level tag only because the prompt tells it to.
- **`DEFAULT_OWNER_ONLY` copy (quality I3):** done. test-at.sh "DEFAULT_OWNER_ONLY is the same in run-guard.sh and sup_ask.py" greps both files and compares them.
- **Spec M2 (`ready --pack` prints nothing when nothing is set):** kept as the documented deviation.
- **Concern 4 (from the earlier answer):** the refusal now says the owner can still be asked directly in the chat, or can set `autonomy strict`.

## Checks (real output)

- `bash scripts/tests/test-at.sh`: `test-at: 588 passed, 0 failed`. It includes the `at pr` tests with gh stubbed.
- `python3 scripts/tests/test_sup_workers.py`: `Ran 66 tests ... OK`.
- Other supervisor tests:
  - test_sup_ask: 28 OK
  - test_sup_tick: 28 OK
  - test_sup_guard: 25 OK
  - test_sup_land: 72 OK
  - test_sup_flow: 5 OK
  - test_sup_watch: 54 OK
- `test-hooks.sh` was not run. It mentions `at pr merge` only as text for the hook to match and never calls `pr_merge.py`.

Files changed this round, all under /home/vi/work/repos/project_template:
- plugins/agents-core/lib/pr_merge.py
- plugins/agents-core/lib/sup_workers.py
- plugins/agents-core/lib/sup_ask.py
- plugins/agents-core/lib/sup_tick.py
- plugins/agents-core/lib/sup_guard.py
- scripts/tests/test-at.sh
- scripts/tests/test_sup_workers.py

```
## Status: DONE_WITH_CONCERNS
## Summary: Fix round 1 done: one validated Merge pending parser (pr_merge.parse_pending) used by Run.pending and sup_workers, hub fallback for the stack hint, parent-inherited Owner only line, --state bound to --task, URL dot segments refused, --wait-max capped at 3600, merge-word check after the Owner-only match, the rulings' tests
## Concerns: strict ticks still get no hub-merge sentence, so the strict prompt stays today's (item 4 allowed this; marked with a simplicity comment); pr_merge.URL is stricter, so a PR url whose owner or repo uses characters outside GitHub's name set is now a usage error
## Files changed: plugins/agents-core/lib/pr_merge.py, plugins/agents-core/lib/sup_workers.py, plugins/agents-core/lib/sup_ask.py, plugins/agents-core/lib/sup_tick.py, plugins/agents-core/lib/sup_guard.py, scripts/tests/test-at.sh, scripts/tests/test_sup_workers.py
## Not checked: run-all.sh, build.py --check and test-hooks.sh were not run (scoped fix round); no live claude tick
```
Report: docs/_plans/_runs/owner-grants-and-merge/phase-4/report-fix-1.md