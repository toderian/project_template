# P1 fix round 2 (the last round): merged findings and the rule for the round

Sources: `re-review-1.md` (reviewer, FAIL: one new false refusal), `re-review-1-security.md` (security
auditor, FAIL: variants of three bypasses survive, one new bypass from round 1).
G is `plugins/agents-core/hooks/block-dangerous-git.sh`.

## The rule for this round

Two rounds of patching one pattern at a time each left a variant open. This round changes the shape instead:

**A relaxation applies only to a command in a strict literal form that the hook can match as a whole. Every
other command gets the base rule (6b7dd61), unchanged.** The strict form is an allow-list: an anchored match on
the raw command text over a character class that has no quote, backslash, `;`, `&`, `|`, `<`, `>`, `(`, `{`,
`$` or newline, except where the form names one. Do not strip, split or rewrite the command and then judge the
rest; where round 0 or round 1 changed how the base splits or strips a command (redirect removal, quote
removal before a split), put the base code back.

A relaxation you cannot put into such a form goes back to the base rule. Report it as dropped, with the
recorded false positives that stay denied because of it. A dropped relaxation is an accepted result of this
round; a bypass is not.

## Per relaxation

1. **Read-only `gh api` inside `$( )`** (G:908-918). Strict form: the command holds `$(` or a backtick, and
   every `gh api` call in it consists of literal words only (`[A-Za-z0-9_./:=,@%+-]`, plus `--jq`/`-q`/
   `--template`/`-t` with one single-quoted argument that holds no `$`), with no `-X`, `--method`, `-f`, `-F`,
   `--field`, `--raw-field`, `--input` or `graphql` among the words of that call. Judge the words of the
   `gh api` call, not the whole command (re-review finding: `[ -f x ]`, `rm -rf`, `tar -xzf`, `grep -F`
   elsewhere in the command were read as fields). Any `$` word inside a `gh api` call next to `$(`: base rule.
   Bypasses to keep denied: `m=-XPUT; p=merge; gh api -H "X:$(date|cat)" $m "repos/o/r/pulls/5/$p"` and
   `-X $GET` with `GET=PUT`. Pass case to add:
   `s=$(gh api repos/o/r/pulls/5 --jq .state); [ -f x ] && rm -rf /tmp/y`.
2. **Imports in a heredoc written to a file** (G:782-809). Strict form: the whole command is exactly one
   `cat > <literal path> <<'TAG'` … `TAG` (quoted tag, nothing before, nothing after, one heredoc), and the
   path does not end in `.py`, `.sh` or `.pth`. Everything else: the base match on the whole text. Bypass to
   keep denied: a Python heredoc with the comment line `# ; cat > f <<Z` followed by a built import.
3. **Lease push of the run's own branch** (G:553-572). Strict form: the whole command, after trimming, is
   exactly `git push <remote> --force-with-lease=<branch>:<40-hex> <branch>` with an optional ` 2>&1` and an
   optional `| tail -<n>` or `| cat` after it; remote and branch from `[A-Za-z0-9._/-]`. Anything else: base
   rule. Bypass to keep denied: the same command followed by ` 2>"/tmp/a;b" +HEAD:main`.
4. **Plain push splitting** (G:728). Put the base code back: round 1's redirect removal made
   `git push origin HEAD:main>&1x` read as branch `mainx` and pass (denied at the base). The older hole
   (`git push origin feat/x 2>&1 +HEAD:main`) is closed another way: a push command with any word after a
   redirection is denied. Deny tests for both; pass tests for `git push origin feat/x 2>&1` and
   `git push origin feat/x 2>&1 | tail -5`.
5. **Variable commands** (G:105-175). Strict form: resolve a variable only when every assignment in the
   command is `name=<literal word>` and every other command word is literal; one variable command word next
   to another (`$p -v x gh`) resolves nothing. Fix the false writer: `$'` and `$"` count only where a quote
   opens in an unquoted state (`py=python3; $py -m pytest -k api | grep 'passed$'` must resolve). Bypass to
   keep denied: `x=echo; p=printf; $p -v x gh; $x pr merge 1`.
6. **Lease sha** (G:553). In an armed run deny `git update-ref` on `refs/remotes/` and a write into
   `.git/logs` (redirect, `tee`, `cp`, `mv`). A forged reflog written with another tool stays a recorded
   residual; say so in the report.
7. **Scratch repositories** (G:1020-1057). Strict form: the command is only `cd <literal path>` and `git …`
   words joined by `&&`, with no function definition, no variable, no `git config`, `ln`, `mv`. Bypass to keep
   denied: `f(){ cd /real; }; cd /tmp/s && f && git reset --hard`.
8. Add a deny test for each bypass line above and for the seven of round 1, and one test that runs the
   hook-approved lease push twice (push, rebase, lease push, rebase, lease push) with the real command text.

## Residuals to state in the report (no change)

- A `Created:` line an agent writes into state.md by hand: the lease still needs the checkout's own last push.
- Python heredocs whose prose names the grant modules stay denied (plan criterion 3 narrowed).
- Pre-existing, filed as follow-ups: `git push origin --mirror>/dev/null`; `python3 -m lib.at grant …`,
  `import_module("lib.at")`, `runpy.run_module("lib.at")`; a function wrapper around `gh`; `hooks/lib/
  run-open.sh:76` without `-I`.
