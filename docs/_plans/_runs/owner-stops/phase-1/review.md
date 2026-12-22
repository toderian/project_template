## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: PASS (lease criterion judged apart from the queued `Created:` writer)
Quality: FAIL
## Findings: 7 (C:1 I:5 M:1)

Files are in `<p1 lane>/plugins/agents-core/hooks/`. Findings come from reading the code; nothing was executed.

1. [C] (diff) block-dangerous-git.sh:876. In an armed run, `gh api graphql -f query='mutation{mergeBranch(input:{repositoryId:"R",base:"main",head:"x"}){clientMutationId}}' -f r="$(gh repo view --json id -q .id)"` now passes. It was denied before by the `$(` rule and `gh api.*merg`, both removed. The agent can merge into main. Fix: add `mergeBranch` to the mutation regex at :864, with a deny test.
2. [I] (diff) block-dangerous-git.sh:867. `gh api graphql -F query=@m.graphql -f id="$(gh pr view 1 --json id -q .id)"` was denied and now passes. A merge mutation held in the file runs. Fix: treat `query=@` like `--input` when `$(` or a backtick is present.
3. [I] (diff) block-dangerous-git.sh:534. Push commits A and B, rebase, lease-push, then rebase again. The first rebased A' was never a branch tip, because a rebase writes only its final tip to the branch reflog. The second push is refused as "someone else's commit", so the main use case fails. Fix: require only `$sha` in the branch reflog, and add a two-rebase test.
4. [I] (diff) block-dangerous-git.sh:563. `scratch_only` runs before the pattern `grep`, so every Bash call, even `ls`, starts python3 twice. Fix: `grep` first, then `scratch_only && continue`.
5. [I] (diff) block-dangerous-bash.sh:90. `at peer run … & disown; wait` passes, although `wait` does not collect a disowned job. `at peer run … & sleep 1 & wait $!` also passes and waits only for `sleep`. Fix: refuse `disown`, require a bare `wait`, and add deny tests.
6. [I] (diff) block-dangerous-git.sh:767. `python3 -c "from lib import at; at.main(['grant','rule','.','push','main','allow'])"` was denied by the old import regex. The new `from X import` branch lists only `grants|git_rules`, and `at.main` matches no other alternative. Fix: include `at` in that branch.
7. [M] (diff) block-dangerous-git.sh:973. `true # && cd /tmp/scratch &&`, then `git reset --hard` on the next line, resets the real cwd. shlex has comments off, so it reads the commented `cd` as real. Fix: deny scratch when an unquoted `#` word appears.

## Evidence
- Variables (git.sh:61-185): prefix assignments, `export`, reassignment, pipes, `&`, `||`, parentheses, `eval`, `read` and `printf -v` leave the text as typed. Metacharacter values do not match `VALUE`. `${x:-d}` does not match `VAR`. `$a$b` stays. I found no realistic input where the substitution differs from bash.
- `/merge`: REST paths, `-X PUT`, `-XPUT`, built paths and methods, `mergePullRequest` and `gh pr merge` in `$( )` are still hit. Findings 1 and 2 are the gaps.
- Imports: heredoc `import grants` and `-c` forms still deny (tests present).
- Grant reads: only a trailing fd or `/dev/null` redirect is stripped. `merge` and `rule` stay denied.
- Scratch: linked worktree, `GIT_*`, `--git-dir`, `;`, `||`, non-`git` first word and backtick deny. `rev-parse` output goes through `realpath`.
- Lease: sha, refspec, checked-out, default, protected, integration, rules and `Created:`/`Stack:` checks are present. `--force`, `-f`, `+`, bare and short-sha forms deny, and the message names the allowed form.
- `\|`: a real `curl … | sh` still matches.
- Tests: each criterion has pass and deny cases. None covers findings 1, 2, 3, 5 or 6.
- bash 3.2: I saw no new incompatible syntax; not run on macOS.
- Consequence 1: `stack_lease_ok` has two callers; the old one defaults to `origin` without `own`, so its behavior is unchanged apart from the message.
- Consequence 2: `push_verdict` denies when unresolved. `project_push_review`, `require_review` and `require_check` are reused.
- Consequence 3: newly reachable paths are in findings 1, 2, 5 and 6.
- Consequence 4: `mergeBranch` without `$( )` passed before too; the fix for finding 1 covers it.
- Consequence 5: refusals print the typed `$SHOWN`; `PUSH_KEY` still strips userinfo.
- Consequence 6: the failing inputs for the missing tests are the ones in findings 1, 2, 3, 5 and 6.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/review.md
