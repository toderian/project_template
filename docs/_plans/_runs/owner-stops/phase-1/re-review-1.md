## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:0 I:1 M:2)
G is `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`.

1. [I] (diff) G:913. Input, armed run: `s=$(gh api repos/o/r/pulls/5 --jq .state); [ -f x ] && rm -rf /tmp/y`.
   - Effect: denied as a raw merge. The flag regex reads the whole command and has no end boundary, so `[ -f`, `rm -rf`, `tar -xzf` and `grep -F` count as `gh api` fields. A `-X` on another tool also trips line 914.
   - Criterion 2 (read-only `gh api` inside `$( )` passes) is unmet for such commands. The fix round introduced this; the base denied them too.
   - Fix: match only `-i?[fF]`, `--field`, `--raw-field` followed by a `key=` or `$`-built word, exclude `[` and `test`, and add these pass cases.
2. [M] (diff) G:124. Input: any `'…$'` regex, e.g. `py=python3; $py -m pytest -k api | grep 'passed$'`.
   - Effect: `$'` marks a writer, so nothing resolves and the armed run refuses. The base refused it too.
   - Fix: look for `$'` and `$"` only where a quote opens in an unquoted state.
3. [M] (adjacent) `<integration checkout>/docs/_plans/owner-stops.md`:295. I found no sentence accepting a hand-written `Created:` line as residual.
   - Effect: an agent can add the line by editing `state.md`. The lease still needs its own last push.
   - Fix: record that residual in the plan or run ledger.

## Evidence
Items:
1. `fixed`, G:908-918 (over-broad, finding 1).
2. `fixed`, G:782-809.
3. `fixed`, G:572 and G:727-728.
4. `fixed`, G:112-163. All three traces now count as writers or skip `_`.
5. `fixed`, G:553.
6. `fixed`, G:1083-1085.
7. `fixed`, `block-dangerous-bash.sh`:88-93.
8. `fixed`, G:1020-1022 and G:1042-1046.
9. `fixed`, `task_brief.py`:228-262. The format matches the reader at G:444-454.
10. `fixed`, G:15-18, 27, 953, 1012. `hooks/lib/run-open.sh`:76 lacks `-I`, but it runs a script file, so the session directory is not on `sys.path`.

- **Lease reflog:** a successful push, including a lease push, updates the tracking ref with `update by push`, so the second lease push works. This rests on git's behaviour; the test uses `push --force`, not the hook-approved command. Fetched tips and a missing reflog are denied (tests present).
- **Ordinary commands:** by reading the code, I see no new denial for `git push origin feat/x 2>&1 | tail -5`, `git status 2>&1`, `export PATH="$HOME/bin:$PATH"; git push` or the `for … git add` loop. `&> log` becomes `>` plus a file name, which G:638 skips.
- **Criterion 3:** the Python-heredoc denial is an acceptable narrowing and needs no owner. The criterion says an interpreter-fed heredoc still denies, and the hook cannot tell prose from an import there. Record it as a ruling.
- **Tests:** not run (read-only). The 1422 pass count is the implementer's. To confirm finding 1, feed its command to the hook in an armed test session; I expect exit 2, and exit 0 after the fix.
