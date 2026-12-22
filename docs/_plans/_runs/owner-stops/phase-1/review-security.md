## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/review-security.md

## Categories checked
A01 Access Control, A05 Injection (shell parsing), A06 Insecure Design, A09 Logging, A10 Fail-closed, ASI02 Tool Misuse, ASI03 Privilege Abuse, LLM06 Excessive Agency.

This was a static trace; nothing was executed. Before fixing, the execution worker should replay findings 1-6 as hook payloads. Expected: base exits 2, current exits 0. Findings 1, 3 and 4 need an armed session; 3 also needs a `Created:` or `Stack:` branch.

G = `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`
B = `block-dangerous-bash.sh` in the same folder

## Findings
1. [I] (diff) G:864 — **High, A01.** The blanket `$(` rule was removed for writing `gh api` calls too; the plan allows only read-only ones.
   - `gh api -X PATCH repos/o/r/git/refs/heads/main -f sha=$(git rev-parse HEAD) -F force=true` force-moves `main` with no git-rule check.
   - `p=merge; gh api -f "commit_title=$(git log -1 --format=%s | head -1)" -X PUT "repos/o/r/pulls/5/$p"` merges a PR. The `|` inside `$( )` puts the method and path in a segment without `gh api`.
   - Fix: when the command holds `$(` or a backtick, keep denying any `gh api` with a non-GET method, a field flag, `--input` or `graphql`. Test the method on the whole command, not per segment.
2. [I] (diff) G:765-767 — **High, ASI03.** The new import match misses real imports, so an agent can write its own merge grant or git rule.
   - `python3 -c 'import sys; sys.path.insert(0,"<agents-core>"); from lib import at; at.main(["grant","merge","T-1"])'` passes because `at` was dropped from the `from X import` list.
   - `PYTHONPATH=<lib> python3 -c $'import sys\nimport grants as g\ng.set_rule("*","merge","*","allow")'` passes because deleting the backslash leaves `nimport`.
   - `printf '%s\n' 'import grants as g' 'g.set_rule(…)' | python3` passes because `%s\n` precedes `import`.
   - Fix: restore `at` and add `main` to the call list. Use the anchored match only for heredoc bodies; keep the base pattern for `-c`, `<<<` and piped text.
3. [I] (diff) G:554 — **High, A01.** The lease pattern accepts a segment cut at `2>&1` and never sees the later arguments.
   - `git push origin --force-with-lease=feat/own:<sha> feat/own 2>&1 +HEAD:main` also force-pushes `main`.
   - Fix: remove `N>&M` redirects before splitting on `&`, then require the pattern to match the whole command.
4. [M] (diff) G:115-141 — **Medium, A05.** `expand_vars` misses some writers, so the fences read `echo` while bash runs `gh`.
   - `_=echo; : gh; $_ pr merge 1`
   - `x=echo; \read x <<< gh; $x pr merge 1`
   - `x=echo; export x'='gh; $x pr merge 1`
   - Medium because it needs deliberate obfuscation, and finding 9 already gives the same result at base.
   - Fix: never resolve `_`. Remove quotes and backslashes before the writer and count checks. Treat `export` or `readonly` with a non-literal argument as a writer.
5. [M] (diff) G:532-536 — **Medium, A01.** Reflog membership does not prove authorship. After a fast-forward `git pull`, a colleague's tip is in the reflog, so `git commit --amend` plus a lease push drops it.
   - Fix: reject dropped commits whose reflog entry is a pull, merge or reset.
6. [M] (diff) G:1015-1021 — **Low.** The scratch check runs before the command does. `git -C /tmp/s config core.worktree /real && git -C /tmp/s clean -fdx` cleans `/real`.
   - Fix: deny when the command also holds `git config`, `ln` or `mv`.
7. [M] (diff) B:87-91 — **Low.** `at peer run … & disown; wait` passes, although `wait` collects nothing.

Follow-ups, not blocking:

8. [I] (pre-existing) G:709 — High. `git push origin feat/x 2>&1 +HEAD:main` passes where the rules allow `feat/x`; same cause as 3.
9. [I] (pre-existing) G:860 — High. `f(){ gh "$@"; }; f pr merge 1` passes.
10. [I] (pre-existing) G:210-222 — High. `: $((1<<E))`, then `git push --force origin main`, then `E` on separate lines: the push is dropped as a heredoc body.
11. [I] (pre-existing) G:767 — High. `import lib.at as a; a.main([...])` passes.
12. [I] (pre-existing) G:861 — High. The ref PATCH in 1 with a literal sha passes, as does `gh api -X DELETE` on branch protection.

## Passes
- **Variables:** `;` or `&&` in values, differing assignments, subshells, blocks and `IFS=` stay unresolved.
- **Merge:** glued `-XPUT`, `--method=PUT`, literal merge paths, GraphQL mutation names and `gh pr merge` in `$( )` deny.
- **Grant reads:** `at grant list` only prints usage; writes still deny.
- **Scratch:** symlinks, linked worktrees, `--git-dir`, `GIT_DIR=` and an inline `TMPDIR=` deny.
- **Lease:** other refspecs, `--force`, a wrong sha, and default or protected branches deny. A hand-written `Created:` or `Stack:` line is the accepted residual.
- **Bash:** real `curl … | sh` pipes deny.
- **Logging:** messages show the typed command, as before.

## Tests at risk
None removed. Findings 1-5 have no deny test.

## Summary
FAIL: three High bypasses introduced by the diff (writing `gh api`, grant imports, truncated lease push).
