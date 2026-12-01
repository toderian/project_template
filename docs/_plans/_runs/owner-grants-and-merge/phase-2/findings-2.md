# Phase 2 findings, round 2

Sources: re-review-1-security.md (FAIL: 1 C, 2 M), re-review-1.md (PASS, 2 M).

1. [C] plugins/agents-core/hooks/block-dangerous-git.sh:207,170-174 and pr_merge.py:342,202 — the lease exception and `at pr stack` accept `refs/heads/main` / `heads/main` (any `/` path) and compare plain names, so an agent can force-push the default or a protected branch. (re-review-1-security #1)
   Ruling: in both places accept only a branch name for which `git check-ref-format --branch <b>` succeeds and which does not start with `refs/`, `heads/`, `remotes/`, `origin/`, and is not `HEAD` or `@`; compare the normalised short name against default, protected and integration branches. Hook tests: `refs/heads/main` and `heads/main` with a matching `Stack:` line are denied; `at pr stack` refuses them too.
2. [M] block-dangerous-git.sh:386-389 — `g=gh; $g pr merge 1` and `merg${x}e` in a `gh api` path pass. (re-review-1-security #2)
   Ruling: treat `${` or a bare `$name` in a command that also holds `gh`, `pr merge` or `/merg` as a hit in an armed run. Tests for both forms.
3. [M] block-dangerous-git.sh:170-187 — default-branch check reads the push directory; `cd /tmp && git push --force-with-lease=…` or a clone without `origin/HEAD` falls back to the protected list alone. (re-review-1-security #3)
   Ruling: refuse the lease exception when the push directory is unknown or `origin/HEAD` cannot be resolved there. Test for the `cd /tmp` form.
4. [M] pr_merge.py:226,234 — if `gh pr view` fails before the PR kind is known, `refuse()` takes the code path (writes `Merge pending:`, notifies), against ruling 9. (re-review-1 #1)
   Ruling: while the kind is unknown, refuse with exit 3, no `Merge pending:` and no notice. Test.
5. [M] pr_merge.py:130-132 — `Run.notify` reads `at notify`'s private dedupe dir; a missing notify command or an unusable `.sent` gives a false `Note: merge notice failed`. (re-review-1 #2)
   Ruling: make `at notify` exit non-zero only when a configured send fails (0 when no command is configured: nothing to send, not a failure; the caller writes no note then), and have `Run.notify` use the exit code; drop the copied path logic. Test.

Accepted, no change: the fence denies a command that mixes a text tool with a shell (`grep 'gh pr merge' f; bash build.sh`); fails closed (re-review-1-security, closing note).
Noted: test_run_watch `test_finding4_a_new_watcher_waits_for_a_restart_still_running` failed once in the full suite and passed 3/3 on rerun; timing flake, not in this phase's files.
