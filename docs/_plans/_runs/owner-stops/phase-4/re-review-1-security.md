## Status: DONE
## Verdict: PASS
## Categories checked: A01, A03, A05, A08, A09, A10; ASI02/03/05
## Tests at risk: none deleted or weakened
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-4/re-review-1-security.md

Static review; nothing executed. Lines are in `<p4 lane>/plugins/agents-core/lib/pr_merge.py` unless prefixed `hook:`.

## Items
- **1, fixed** (525, 533, 592, 679). Remote and full destination are explicit, so `push.default`, `branch.*.merge`, `remote.*.push`, `pushDefault` and `pushRemote` have no effect. The hook reads rewritten push URLs (hook:275), which covers `pushInsteadOf`.
- **2, fixed** (685; hook:308, 314). `ask` neither uses a yes nor parks. The only other `AGENT_ID` use (hook:564) adds a restriction, so the id grants nothing.
- **7, partly** (85). `BASH_ENV`, `ENV` and exported functions are dropped; `SHELLOPTS` is not (follow-up 1).
- **10, fixed** (835-840).
- **11, fixed** (657-659). Checked before `git add`; also catches paths the bump command staged itself.
- **12, fixed** (435-438).

No new High or Critical issue.

## Follow-ups
1. Medium (diff) :85. `SHELLOPTS=noexec` should make bash parse the hook without running it and exit 0, opening every gate. It stays Medium, as `BASH_ENV` was: a script that pushes is already an accepted residual.
   - Fix: run `bash -p`, which ignores `SHELLOPTS`, `BASH_ENV`, `ENV` and inherited functions.
   - Worker check: `echo '{"cwd":"/tmp","tool_input":{"command":"git push --force origin main"}}' | env SHELLOPTS=noexec bash <p4 lane>/plugins/agents-core/hooks/block-dangerous-git.sh; echo $?`. Expected: 0; without `SHELLOPTS`, 2.
2. Medium (diff) :85. `PATH` (a fake `bash` or `jq`), `XDG_STATE_HOME` and `HOME` (forged rules) remain inheritable. `GIT_CONFIG_*` reaches hook and push alike, so it cannot split their destination, but it can switch off `agents.peerRequired` or `agents.checkRequired`. Fix: the outer hook refuses `at pr ready|stack` with environment assignments.
3. Low (diff) :592. `push.followTags` and `push.recurseSubmodules=on-demand` can push extra tags or submodules unchecked. Fix: add `--no-follow-tags --recurse-submodules=no`.
4. Low (adjacent) :388-391. `after_merge` still writes gh's `oid` raw to state.md. Reuse the item 12 check.

## Summary: both High findings are closed; P4 can proceed.
