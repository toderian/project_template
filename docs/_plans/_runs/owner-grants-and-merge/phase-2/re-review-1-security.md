The re-review fails. Items 1, 4 and 5 are resolved. Item 8 adds a new Critical bypass: an agent can force-push the default or a protected branch.

1: resolved — a PR is now a marker-hub PR only when its URL's `host/owner/name` matches the identity recorded in `hub.json` when the owner granted it (`grants.py:181-198`, `:349`). Repointing the checkout's remote no longer changes the answer. The supervisor-profile clause is removed. The no-marker rule now also requires a file under `docs/tasks_manager/`; its local-identity residual is accepted.
4: resolved — I re-ran my earlier probes against the hook with an armed run, all exit 2: `awk system()`, `sed e`, `echo|bash`, `printf|sh`, `$(echo merge)`, a backtick, `python3 -c` subprocess, `gh alias set`, `curl $(gh auth token)`. Also exit 2: `eval`, `env gh`, `command gh`, `\gh`, `xargs gh`, `ruby -e`. Still allowed, exit 0: `grep 'gh pr merge' f`, `echo "gh pr merge" > notes.md`, `sed -i`, `awk '{print}'`, `python3 -c "print(1)"`, `gh pr view`. Not caught, exit 0: building the command from a shell variable (finding 2). The ruling did not list that form.
5: resolved — a missing or true `isCrossRepository` refuses, and a `PR:` line is required on both paths (`pr_merge.py:248,251`). `reserved()` keeps the default, integration and protected branches. The ref is percent-encoded with `quote(safe='/')`.
8: open — the branch check compares plain names only, and the regex accepts `/` in the branch. A branch written as a full ref name passes as an ordinary stacked branch, but git pushes to the real default branch.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 access control (hub identity, fork and `PR:` gates, protected-branch push gate), A03 injection (refspec and ref-name aliasing, shell string building in the fence), A04 insecure design (lease exception), LLM06 excessive agency (agent-written `Stack:` line, agent-armed marker), deleted security tests (none)
## Findings:
1. [C] plugins/agents-core/hooks/block-dangerous-git.sh:207,170-174 — The lease regex `[A-Za-z0-9._/-]+` accepts `refs/heads/main`, `heads/main` and `refs/heads/master`. `stack_lease_ok` checks those strings against the protected list, `origin/HEAD` and the integration column as plain names, so none of them match.
   - Exploit: the agent appends `Stack: refs/heads/main u f <sha>` to its own state.md. Then `git push --force-with-lease=refs/heads/main:<sha> origin refs/heads/main` exits 0 in the hook. `heads/main` exits 0 too.
   - I checked this against a real bare remote. Both forms report `main -> main (forced update)` and rewrite `main`. `require_review` does not stop it.
   - `at pr stack` has the same gap (`pr_merge.py:342`, `reserved()` at :202): it accepts `/` in the branch name, and `reserved()` compares plain names.
   - Fix: refuse a branch that starts with `refs/` or `heads/`, or that matches `HEAD`, `@` or `origin/*`. Better, accept only a name for which `git check-ref-format --branch` succeeds and `refs/heads/<b>` resolves to the same ref. Then compare the short name. Add hook tests for `refs/heads/main` and `heads/main` with a matching `Stack:` line.
2. [M] plugins/agents-core/hooks/block-dangerous-git.sh:386-389 — Building the command from a shell variable is still allowed in an armed run: `g=gh; $g pr merge 1` and `gh api -X PUT repos/o/r/pulls/1/merg${x}e` both exit 0. `$(` and backtick are caught, but `$var` and `${` are not. Suggest treating `${` or a bare `$name` as a hit in a `gh api` segment, as `$(` already is, or record this form in the plan's Risks next to script files.
3. [M] plugins/agents-core/hooks/block-dangerous-git.sh:170-187 — The default-branch check runs against the push directory, which is not reliable: `cd /tmp && git push --force-with-lease=next:<sha> origin next` exits 0. The integration check reads the state file's checkout, not the target repo. Neither is exploitable once finding 1 is fixed, but a clone with no `origin/HEAD`, or an unknown `cd` target, falls back to the protected list alone. Suggest refusing the exception when `PUSH_DIR_KNOWN` is empty or `origin/HEAD` cannot be resolved.

Other item 8 checks hold. Denied: `--force`, `+main`, a lease with `next:main`, a lease chained with a second force push (`;` or a newline), a branch with no `Stack:` line, plain `main`, the integration branch, and a session that never armed the run. The exception still calls `require_review`.

The new fence also blocks a few ordinary commands. When any part of a command runs a shell or interpreter, the text-tool skip turns off for the whole command, so `grep 'gh pr merge' f; bash build.sh` is denied. It fails closed, so I accept it.

## Tests at risk: none. No security test was deleted or weakened.
## Summary: FAIL. The narrow force-push exception lets the agent force-push `main` by writing it as `refs/heads/main` or `heads/main`, in the hook and in `at pr stack`.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/re-review-1-security.md