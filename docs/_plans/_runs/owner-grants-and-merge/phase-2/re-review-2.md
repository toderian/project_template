1: open. The hook (`block-dangerous-git.sh:168-170`) and `at pr stack` (`pr_merge.py:199-206`) now accept `tags/<name>`. I ran it against a real bare remote and it force-rewrote the release tag: `v1 -> v1 (forced update)`, hook rc=0. `refs/heads/main` and `heads/main` are fixed. Every other alias I tried is denied or harmless: `main.`, `main/`, `.main` and `main.lock` all gave rc=2. `@{u}` and `main~0` cannot pass the regex. `Main` is a separate branch on a case-sensitive remote and was not force-updated. `MAIN` failed to push.
2: open. `g=gh; $g pr merge 1`, `$p` holding `.../merge` and `$m` holding `/merge` are all denied now. Still allowed in an armed run (rc=0): `x=merge; gh pr $x 1`, `gh pr "$x" 1`, `gh pr m${x}erge 1` and `m=merge; gh api -X PUT repos/o/r/pulls/1/$m`. The ordinary commands from 2b stay allowed: `gh pr view "$url"`, `gh pr create --base "$b"`, `gh run view $id` and `at pr merge "$URL"`.
3: resolved. The lease is refused when `PUSH_DIR_KNOWN` is empty or `origin/HEAD` does not resolve (`:180-182`). One limit: `origin/HEAD` is local state the agent can change (finding 3 below).
4: resolved. `seen["hub"]` starts as `None`, and `refuse()` exits 3 with no `Merge pending:` line and no notice when the kind is not `False` (`pr_merge.py:233,312-315`).
5: resolved. `Run.notify` uses only the exit code of `at notify` (`pr_merge.py:120-129`). `at notify` returns 0 when no command is configured or the event was sent earlier, and 1 when a send fails or times out.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 access control (lease exception, protected and default branch checks, raw-merge fence), A03 injection (ref-name aliasing, commands built from shell variables), A04 insecure design (agent-writable trust inputs), LLM06 excessive agency, failure-path exposure (refusal and notice paths), deleted security tests (none)
## Findings:
1. [I] plugins/agents-core/hooks/block-dangerous-git.sh:168-170, plugins/agents-core/lib/pr_merge.py:202-206 — The prefix denylist has no `tags/`, and `git check-ref-format --branch tags/v1` succeeds.
   - Exploit: the agent writes `Stack: tags/v1 …` in its own state.md. Then `git push --force-with-lease=tags/v1:<sha> origin tags/v1` rewrites the remote tag `refs/tags/v1`. I confirmed this on a real remote.
   - Fix: make `at pr stack` push `<b>:refs/heads/<b>`, and have the hook accept only that exact refspec. That pins the destination to a branch. Smaller fix: also refuse `tags/`, `notes/` and any first part that names a remote. Add tests for both.
2. [M] block-dangerous-git.sh:406-407 — A variable in the gh subcommand slot, or in a `gh api` path that ends in `$m`, is not a hit.
   - Fix: count a `$`/`${` inside the first word after `gh pr` as a hit. Also count any `$` inside a `gh api` path argument. Neither rule catches `gh pr view "$url"`.
3. [M] block-dangerous-git.sh:182,222 — The default-branch and protected-branch inputs are agent-writable, and the hook allows both commands that change them in an armed run (rc=0).
   - `git remote set-head origin <other>` changes what the hook reads as the default branch.
   - `git config agents.protectedBranches none` empties the protected list.
   - Together they let the agent force-push the real default branch. The protected-list config was already trusted; the `set-head` route is new with this exception.
   - Fix: deny `remote set-head` (except `--auto`) and writes to `agents.protectedBranches` in an armed run. Otherwise, record the residual in the plan's Risks.
## Tests at risk: none. No security test was deleted or weakened.
## Summary: FAIL. The force-push exception now refuses `refs/heads/main` and `heads/main` but still rewrites a remote tag through `tags/<name>`. A merge built from a variable still passes in the gh subcommand slot. Items 3, 4 and 5 are resolved.

My probe script is at /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rr2-probe.sh. It runs against a real bare remote.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/re-review-2.md