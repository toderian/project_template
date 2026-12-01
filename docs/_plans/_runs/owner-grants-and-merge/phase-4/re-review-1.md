## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] plugins/agents-core/hooks/lib/run-open.sh:22-29: `pending_merge_urls` does not match `parse_pending` exactly. It counts lines that `parse_pending` drops: a line with no branch, a `merge_requests` URL, a nested path or a `host:port`. When that happens, run-guard treats the run as only awaiting merges, but `_blockers` keeps the dependant blocked. That is the fail-safe direction. The reverse gap is small: `parse_pending` accepts `Merge pending:https://…` with no space after the colon, and the awk pattern needs `[[:space:]]`. In that case the supervisor frees the child, but run-guard does not count the line as awaiting merge. `pr_merge.refuse` always writes the space, so only a hand-written line hits this. Fix: state the difference in a comment, or require a space in `parse_pending`.
2. [M] plugins/agents-core/lib/sup_ask.py:171-173: the docstring says the parent's section is inherited "as run-guard.sh's unattended_owner_only reads it". That shell function (run-guard.sh:217) reads only the task's own file and never follows `Parent`. The code is right; the comment claims the two match when they do not.

## Evidence
- Item 1 fixed: `parse_pending` is at pr_merge.py:137-148, and both `Run.pending` (:113-116) and `sup_workers.pending_merges` (:444) use it. `stack_hint` (:448-462) gets only validated tokens. Covered by the test-at parse_pending case (`$(id)`, `f;x`, no branch, merged) and `test_an_injected_url_or_branch_never_reaches_the_prompt_nor_frees_the_child`.
- Item 2 fixed: the worktree is read first, then `<hub>/docs/tasks_manager/_runs/<ID>/state.md` (sup_workers.py:435-445). `test_once_the_worktree_is_gone_the_hint_reads_the_hubs_run_state` covers it.
- Item 3 fixed: `owner_only_line` uses `sup.unattended`, which follows Parent up to 3 levels (sup.py:432). The default applies only when no line is found. The LVT-003 tests cover both the inherited case and the case where the default does not apply.
- Item 4 fixed: LEVEL_RULES names `--state <hub>/…/_runs/<TASK>/state.md`, and `_prompt` fills in the hub (sup_tick.py:371). Strict ticks get no hub-merge sentence, marked with a `simplicity:` comment, as the finding allowed.
- Item 5 fixed: pr_merge.py:93-94 checks the path after `resolve()`, so a symlinked `_runs/<X>` that points at another task is refused too. The guard's `state-path` class also refuses `.` and `..` segments (sup_guard.py:77, fullmatch at :247). A `--state` outside `_runs/` skips the binding, but only a worker can pass one, and a worker can already edit its own state.md, so there is no case to fix.
- Item 6 fixed: pr_merge.py:26 and the guard copy at sup_guard.py:76 are the same pattern. A `.`/`..` owner or repo is refused, and a name like `..foo` still passes.
- Item 7 fixed: pr_merge.py:457-458, with a test at 3601 giving rc=2.
- Item 8 fixed: the order is `CODE_MERGE`, data-loss, then Owner-only at decide, then `MERGE_WORD` (sup_ask.py:199-206). The "merge conflicts in the schema" test gives rc=0.
- Item 9 fixed: an equality test compares `_prompt` with today's join. The diff only appends LEVEL_RULES after TICK_RULES and leaves the TICK_RULES text alone. Without a non-strict level, `_line` adds no `"level"` key.
- Item 10 fixed: tests cover a merge refused at full, data-loss escalated at decide, and a line with no branch ignored.
- Tightening `pr_merge.URL` broke nothing. The phase 2 URL already needed `/pull/` and exactly two path segments, so GitLab `merge_requests` and nested groups were never accepted. The only form now refused is a host with a port or a `user@` part. `GH_HOST` cannot carry a port anyway. A GHE host still matches (`https://ghe.example.com/acme/grant-code/pull/3` is in the tests). I grepped every PR-URL pattern in the repo: run-guard.sh:281 is a deliberately loose detector of merge stops, block-dangerous-git.sh has no URL pattern, and grants.repo_identity only computes identity. None of them needs to share the gate's set.
- Rulings respected: the M5 level tag, the `DEFAULT_OWNER_ONLY` equality test and the `ready --pack` silence were not re-raised.
- Consequences 1: `Run.pending` keeps its signature. Its callers `refuse` (:338) and `cmd_status` (:357) now skip invalid lines, so `cmd_status` no longer shows a malformed hand-written pending line. That is acceptable: such a line was never actionable.
- Consequences 2: `sup.unattended` returns `[]` when there is no section, so the default applies. `grants.level` fails to strict.
- Consequences 3: the new path writes only `_err` output for refusals and the prompt text. No new state is written.
- Consequences 4: the same-uid fake `Merge pending:` line that frees a dependant is the residual risk the plan already names.
- Consequences 5: an escalation refusal prints the reason. Nothing is persisted.
- Consequences 6: an injected `$(…)` URL, a `;` branch, a `..` owner, `--wait-max 3601` and another task's `--state` each fail a named test.
- Checks I ran: `test-at.sh` gave 588 passed, 0 failed. All 11 `test_sup_*.py` files passed, `test_sup_workers` included. There is no `test_pr_merge` file.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-4/re-review-1.md