## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:1 I:0 M:2)
1. [C] plugins/agents-core/hooks/lib/run-open.sh:28-33 and plugins/agents-core/hooks/run-guard.sh:153-168: the check "every row committed, `Merge pending:` lines present: run done, notice lists the PRs" fails for task targets, which is the main ledger path. `plugins/agents-tasks/skills/complete-task/SKILL.md:116-118` says not to archive while `at pr status` exits 3, so the task stays in `_todos/`. `run_guard_open` then keeps reporting "closeout remain". Every way to stop is sent back:
   - `merge:` is sent back as a merge;
   - `owner:` is sent back in a strict run;
   - `owner-only: code-repo merge` is caught by the merge regex.
   The run ends as GAVE_UP after 5 wasted send-backs, never as DONE with the list. The report says "closeout already lists pending PRs", but that does not end the run. This breaks D7 and the Goal: "The run ends when every phase is done; the open merges are listed". Only `state` targets reach DONE, and the test covers only those (test-hooks.sh, `sess-mp`).
2. [M] run-guard.sh:231-233: `at grant show` is checked only for `task` targets. A run armed as a `state` target cannot become strict from a grant record (only the section makes it strict). The brief scopes grants to "armed task", so this is minor.
3. [M] test-hooks.sh, fake `bin/at`: only the `grant check` timeout is tested. A hanging `grant show` is not, although the code drops it to non-strict the same way.

## Evidence
- Step 1, typed reasons. Met: the regex at run-guard.sh:268 matches `owner-only:` only, and `owner:` passes only when the run is not strict (run-guard.sh:272-273). The docs are at SKILL.md:59-63 and run-state.md:133-145.
- Step 2, strict mode. Met:
  - The section is read at run-guard.sh:218-222. A grant record is found by grepping `\((merge|level): ` in the output of `at grant show`, which matches `at.py:1717-1719` and `eff['from']` (grants.py:279/282).
  - A plan's `task_file:` is resolved at run-guard.sh:235-240.
  - Matching goes through the real `at grant check`, which uses `owner_only_match` (grants.py:295). The generic data item needs `data-loss:`.
- Merge send-back in any run, supervised or not. Met: `SEND_BACK=merge` at run-guard.sh:268-269 is set before the supervisor branch. It is counted through the shared COUNT path (run-guard.sh:318-327). The hint text at run-guard.sh:338-341 matches the plan. The strict hint at run-guard.sh:342-345 matches too.
- DONE with `Merge pending:`. Met for `state` targets only (run-guard.sh:156-168, `pending_merges` excludes `Merged:`). Not met for task targets: see [C] 1.
- Step 3, the default `Owner only:` line. Met at unattended-run/SKILL.md:116 and 126-130: no hub PRs, merge is never a stop, the owner confirms the line, chat grants stay in the store.
- `AGENTS_SUPERVISOR` set: no strict check. Met (run-guard.sh:270) and tested.
- Fails open. Met: `timeout 5` wraps every `at` call (run-guard.sh:212-216), any exit code other than 1 lets the stop through (run-guard.sh:258), and an unreadable file gives no section. Both cases are tested.
- No section and no grant: today's behaviour. Met (`sess-k` test). The only change is the D7 merge send-back, which the plan applies to every run.
- The cap still applies (MAX_SENT_BACK=5): tested by "a real stop … gets through after the cap".
- I ran `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 592 passed, 0 failed.`, all 21 `typed:` cases pass.
- Size: about 213 lines changed against a target of about 200. Acceptable. execute-plan/SKILL.md is 428 lines, under the 500 limit.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-3/review-spec.md