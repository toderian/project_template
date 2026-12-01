# Phase 2 findings, round 3

Source: re-review-2.md (FAIL: 1 I, 2 M). Items 3-5 of round 2 resolved. Probe script against a real
bare remote: /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rr2-probe.sh

1. [I] block-dangerous-git.sh:168-170, pr_merge.py:202-206 — `tags/v1` passes `plain_branch`, so the lease exception force-rewrites a remote tag. (re-review-2 #1)
   Ruling (structural): pin the destination. `at pr stack --push` pushes `git push --force-with-lease=refs/heads/<b>:<sha> origin <b>:refs/heads/<b>`; the hook's exception accepts only that exact shape (same `<b>` three times, destination `refs/heads/<b>`). Keep `plain_branch`, and also refuse a first path part of `tags`, `notes`, `remotes`, `heads`, `refs`, or any configured remote name. Tests: `tags/v1` denied in both places; the pinned form passes for a Stack: branch on a real bare remote (rerun the probe and quote its output).
2. [M] block-dangerous-git.sh:406-407 — variable in the `gh pr` subcommand slot (`gh pr $x 1`, `gh pr "$x" 1`, `gh pr m${x}erge`) or at the end of a `gh api` path (`.../pulls/1/$m`) passes. (re-review-2 #2)
   Ruling (structural, no more word lists): in an armed run, deny (a) a `gh pr` whose subcommand word contains `$` or a quote-built word, and (b) any `gh api` call using method PUT (`-X PUT`, `--method PUT`, `-XPUT`) or with a `$` anywhere in its path argument. Ordinary `gh pr view "$url"`, `gh pr create --base "$b"`, `gh run view $id`, `gh api repos/o/r/pulls/1` (GET) stay allowed. Tests for every listed form.
3. [M] block-dangerous-git.sh:182,222 — `git remote set-head origin <other>` and `git config agents.protectedBranches …` are allowed in an armed run and change what the exception trusts. (re-review-2 #3)
   Ruling: in an armed run deny `git remote set-head` except `--auto` / `-a`, and any `git config` write to `agents.protectedBranches` (any scope). Tests: both denied armed; `git remote set-head origin --auto` allowed; reads (`git config --get agents.protectedBranches`) allowed.
