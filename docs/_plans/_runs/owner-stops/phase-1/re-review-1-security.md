## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked
A01, A05, A06, A08 (module shadowing), A10, ASI02, ASI03, LLM06.

This was a static trace; nothing was executed. Replay findings 1-7 as hook payloads. Expected for each: base exits 2, current exits 0. 1 and 5 need an armed session; 3 needs a valid lease setup.

G = `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`

## Original findings
| # | State | Where |
|---|---|---|
| 1 `gh api` | partly | G:911-917, finding 1 |
| 2 imports | partly | G:793-805, finding 2 |
| 3 lease push | partly | G:572, 728, finding 3 |
| 4 variables | partly | G:129-134, finding 5 |
| 5 lease sha | partly | G:553; fetched or pulled tips deny, finding 6 |
| 6 scratch | partly | G:1021, 1045 closed; finding 7 |
| 7 `disown`/`wait` | closed | `block-dangerous-bash.sh`:92-93 |

## Findings
1. [I] High (diff) G:913-915: `m=-XPUT; p=merge; gh api -H "X:$(date|cat)" $m "repos/o/r/pulls/5/$p"`
   - Effect: merges a PR. The whole-command test never sees a method held in a variable. `-X $GET` with `GET=PUT` also passes, because `GET[);]*$` matches the variable name.
   - Fix: with `$(` or a backtick present, deny any other `$` word in the call, and accept only a literal `GET`.
2. [I] High (diff) G:793-803: a comment inside a Python heredoc switches the broad import match off.
   ```
   python3 - <<'X'
   # ; cat > f <<Z
   import sys
   sys.path.insert(0,"<lib>")
   eval(compile("\nimport grants as g\ng.set_rule('*','merge','*','allow')","","exec"))
   X
   ```
   - Effect: the agent writes its own merge rule.
   - Fix: `file_docs_dropped` must track every heredoc and match `cat` only on real shell lines.
3. [I] High (diff) G:572, 728: `git push origin --force-with-lease=feat/own:<sha> feat/own 2>"/tmp/a;b" +HEAD:main`
   - Effect: also force-pushes `main`. Quotes are removed before the split on `;`, so the lease pattern matches the truncated segment.
   - Fix: split outside quotes, or deny a lease push whose command has a quoted separator.
4. [I] High (diff, new in this round) G:728: `git push origin HEAD:main>&1x`
   - Effect: bash pushes `main` and writes to a file named `1x`. The hook deletes `>&1`, reads branch `mainx`, and the default rule allows it. This needs no armed run. The base refused `main>`.
   - Fix: remove `>&N` only when a separator or the end follows, and replace it with a space. Remove leading digits only when they form a whole word.
5. [M] Medium (diff) G:129-134: `x=echo; p=printf; $p -v x gh; $x pr merge 1`
   - Effect: merges a PR.
   - Fix: resolve nothing when any other command word is a variable.
6. [M] Medium (diff) G:553: `git update-ref refs/remotes/origin/b <other>`, then `git update-ref -m "update by push" refs/remotes/origin/b <sha>`
   - Effect: forges the push entry, so a lease push can drop a colleague's commits. No hook denies either command, or a direct write to `.git/logs/`.
   - Fix: in an armed run, deny `update-ref` on `refs/remotes/` and writes to `.git/logs`.
7. [M] Medium (diff) G:1048-1057: `f(){ cd /real; }; cd /tmp/s && f && git reset --hard`
   - Effect: resets `/real`.
   - Fix: allow only literal `cd` and `git` commands in a scratch command.

Follow-ups, not blocking:

8. [I] High (pre-existing) G:636: `git push origin --mirror>/dev/null` reads as an unknown option and passes from an allowed branch.
9. [I] High (pre-existing) G:728: `git push origin feat/x 2>"/tmp/a;b" +HEAD:main` and `n=0; git push origin feat/x <&$n +HEAD:main` pass.
10. [I] High (pre-existing) G:807: `python3 -m lib.at grant …`, `import_module("lib.at")` and `runpy.run_module("lib.at")` pass.
11. [M] Low (adjacent) `hooks/lib/run-open.sh`:76: `plan_receipt.py` runs without `-I`, so an inherited `PYTHONPATH` applies.

## Passes
- **`gh api`:** `--method=PATCH`, `-XPATCH`, `-X patch`, `command gh`, `env gh`, `/usr/bin/gh`, `GH_…=x gh` and `--input -` deny beside `$( )`.
- **Imports:** `__import__("grants")`, `from lib.at import main`, `at.py grant` and `exec(open("…/grants.py")…)` deny. `.pth` and script files are the accepted residual.
- **Lease:** `&>`, `>&2`, continuations, a second refspec, a doubled or sha-less lease, `+refspec`, `--mirror`, `--all` and `--delete` deny.
- **Variables:** `declare`, `local`, `typeset`, literal `printf -v`, `read`, `mapfile`, `${x:=gh}`, `${x:-gh}`, arrays, `eval` and `alias` deny.
- **Item 10:** G:16, 27, 953 and 1012 all use `-I`. The bash hook has no Python calls, and neither hook exports `PYTHONPATH`. `lib_py` adds only `lib/`.

## Tests at risk
No security test was removed. Findings 1-7 have no deny test.

## Summary
FAIL: three original High bypasses survive in variants, and this round adds a new one (finding 4).
