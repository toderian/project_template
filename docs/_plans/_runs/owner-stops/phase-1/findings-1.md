# P1 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL), `review-security.md` (security auditor, FAIL). Merged by site.
G is `plugins/agents-core/hooks/block-dangerous-git.sh`, B is `plugins/agents-core/hooks/block-dangerous-bash.sh`.
Every item needs a deny test with the exact command given. Before you fix, replay items 1 to 4 as hook payloads
against the base and against your tree (base must exit 2) and keep the result for your report. Run only the
scoped tests.

## Blocking: bypasses the diff introduced

1. G:864-877 — the blanket `$(` rule went away for writing `gh api` calls too; the plan allows only read-only
   ones inside `$( )`. Each of these was denied at the base and passes now:
   - `gh api graphql -f query='mutation{mergeBranch(input:{repositoryId:"R",base:"main",head:"x"}){clientMutationId}}' -f r="$(gh repo view --json id -q .id)"`
   - `gh api graphql -F query=@m.graphql -f id="$(gh pr view 1 --json id -q .id)"`
   - `gh api -X PATCH repos/o/r/git/refs/heads/main -f sha=$(git rev-parse HEAD) -F force=true`
   - `p=merge; gh api -f "commit_title=$(git log -1 --format=%s | head -1)" -X PUT "repos/o/r/pulls/5/$p"`
     (the `|` inside `$( )` puts the method and the path in a segment without `gh api`)
   Fix: when the command holds `$(` or a backtick, deny any `gh api` that has a non-GET method, a field flag
   (`-f`, `-F`, `--field`, `--raw-field`), `--input`, or `graphql`; test the method on the whole command, not
   per segment. Add `mergeBranch` to the mutation names. A plain read (`gh api repos/o/r/pulls/5 --jq .state`
   inside `$( )`) still passes.
2. G:765-767 — the new import match misses real imports, so an agent can write its own merge grant or git
   rule. Each passes now:
   - `python3 -c "from lib import at; at.main(['grant','rule','.','push','main','allow'])"`
   - `python3 -c 'import sys; sys.path.insert(0,"<agents-core>"); from lib import at; at.main(["grant","merge","T-1"])'`
   - `PYTHONPATH=<lib> python3 -c $'import sys\nimport grants as g\ng.set_rule("*","merge","*","allow")'`
   - `printf '%s\n' 'import grants as g' 'g.set_rule(…)' | python3`
   - (pre-existing, same site) `import lib.at as a; a.main([...])`
   Fix: restore `at` in the `from X import` list and add `main` to the call list; use the anchored statement
   match only for heredoc bodies written to a file, and keep the base pattern for `-c`, `<<<` and piped text;
   cover `import lib.at as`.
3. G:554 and G:709 — a segment cut at `2>&1` hides the later arguments:
   - `git push origin --force-with-lease=feat/own:<sha> feat/own 2>&1 +HEAD:main` also force-pushes `main`
   - (pre-existing, same cause) `git push origin feat/x 2>&1 +HEAD:main`
   Fix: remove `N>&M` redirects before splitting on `&`, and require the lease pattern to match the whole push
   command.

## Important

4. G:115-141 `expand_vars` — the fences read `echo` while bash runs `gh`:
   `_=echo; : gh; $_ pr merge 1` · `x=echo; \read x <<< gh; $x pr merge 1` · `x=echo; export x'='gh; $x pr merge 1`.
   Fix: never resolve `_`; remove quotes and backslashes before the writer and count checks; `export` or
   `readonly` with a non-literal argument counts as a writer.
5. G:532-536 — the reflog check is wrong in both directions. After two rebases the first rebased tip was never
   a branch tip, so the second lease push is refused (the main use case fails); after a fast-forward `git pull`
   a colleague's tip is in the reflog, so an amend plus a lease push drops it. Replace it: the lease sha must
   be the newest entry of the remote-tracking ref's own reflog (`git reflog show refs/remotes/<remote>/<branch>`)
   and that entry must be an `update by push`. A tip that arrived by fetch or pull is refused, and so is a
   missing reflog. Tests: push, rebase, lease push, rebase, lease push (both pass); fetch a foreign commit,
   amend, lease push (denied).
6. G:563 — `scratch_only` runs before the pattern `grep`, so every Bash call, even `ls`, starts python3 twice.
   `grep` first, then `scratch_only && continue`.
7. B:87-91 — `at peer run … & disown; wait` and `at peer run … & sleep 1 & wait $!` pass, although `wait`
   collects neither. Refuse `disown`; require a bare `wait` (no argument) after the `&`.
8. G:973 and G:1015-1021 — scratch check: `true # && cd /tmp/scratch &&` then `git reset --hard` on the next
   line resets the real cwd (shlex reads the commented `cd`); `git -C /tmp/s config core.worktree /real && git
   -C /tmp/s clean -fdx` cleans `/real`. Deny scratch when an unquoted `#` word appears, and when the command
   also holds `git config`, `ln` or `mv`.

## The `Created:` writer (now inside your fence)

9. Nothing writes the line the hook reads, so the run's own branch never gets the lease push. Add the writer
   to `at task run-state init` (plugins/agents-tasks/skills/task-ledger/scripts/, the module that handles
   `run-state init`; find it with grep, and another lane changes one default in that file, so touch only what
   you need): when `--branch B` is given, B is not the default, a protected or an integration branch, and no
   remote-tracking ref `refs/remotes/*/B` exists in the code repository, append
   `Created: <branch> <realpath of the git common dir>` to the new run state. With `--code-repo`, use that
   repository. One test for the line, one for a branch that already has a remote-tracking ref (no line). Keep
   the hook's reader and the writer's format in one place in your report.

## Not in this round (follow-ups, pre-existing)

- G:860 `f(){ gh "$@"; }; f pr merge 1` passes.
- G:210-222 `: $((1<<E))` then a push then `E`: the push is dropped as a heredoc body.
- G:861 `gh api -X PATCH …/git/refs/heads/main` with a literal sha, and `gh api -X DELETE` on branch
  protection, pass.
