Item 1 is resolved. Items 2 and 3 are still open: each has a bypass that I reproduced. No ordinary command is falsely denied.

1: resolved. The exception now only accepts `--force-with-lease=refs/heads/<b>:<sha> origin <b>:refs/heads/<b>`, with the same `<b>` all three times. `tags/v1`, `main`, `origin/x`, `+next:…`, an extra argument, `--tags` and `-c remote.origin.mirror=true` are all denied (rc=2). `pr_merge.py:199-209,394` refuses the same names and builds one refspec that both the hook check and the real push use.
2: open. The `gh pr` subcommand slot is closed, and so are `gh api` PUT and `$` in the path (`-Xput`, `--method=put`, `--repo` placement, `m\erge` all rc=2). But a GraphQL merge mutation built from a variable still passes.
3: open. `git remote set-head origin --auto --no-auto next` passes the hook. On real git 2.43 it exits 0 and moves `origin/HEAD` to `next`.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 access control (force-push exception, raw-merge fence, trust-input fence), A03 injection (built words, ref-name aliasing), A04 insecure design (trust inputs the agent can change), LLM06 excessive agency, false-denial regression (the six ordinary commands named in the brief plus `set-head -a`, `--local --get` and a bare read: all rc=0), deleted security tests (none)
## Findings:
  1. [M] plugins/agents-core/hooks/block-dangerous-git.sh:422-427 — In an armed run, `m=merge; gh api graphql -f query="mutation{${m}PullRequest(input:{pullRequestId:\"X\"}){clientMutationId}}"` is allowed (rc=0), and so is the `-F query=` form. The raw-merge fence only looks for the literal word `mergePullRequest`, and `api_path_built` skips the values of `-f`/`-F`. The VAR_TEXT check never fires because no line holds `merg` next to `gh api`. Fix: for `gh api graphql`, deny a `$` in the value of `query=` (`-f`/`-F`/`--field`/`--raw-field`), or deny any query value that holds both `mutation` and a `$`. The allowed form `-f id=$ID` keeps working, since only the `query=` value is checked. This gap probably predates the round, but it is the same built-word class the item 2 ruling targets.
  2. [M] plugins/agents-core/hooks/block-dangerous-git.sh:448-449 — `--auto` anywhere in the line exempts a `set-head`, but git applies a later `--no-auto`/`--no-a` (parse-options). So `git remote set-head origin --auto --no-auto next` is allowed by the hook. Real git then sets `origin/HEAD` to `next`. This moves the default branch the lease trusts, which matters when that default is not in the protected list. Fix: allow only the exact form `git remote set-head <name> (-a|--auto)`, the same exact-shape approach already used for the config read. Add a test for the `--no-auto` form.
## Tests at risk: none deleted or weakened.
## Summary: FAIL. The pinned lease (item 1) is fixed. A merge mutation built from a variable still gets through the raw-merge fence, and `--no-auto` still lets `set-head` change `origin/HEAD`.

Probe scripts:
- /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rr3-audit.sh
- /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rr3-b.sh
- /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/sh2.sh

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/re-review-3.md