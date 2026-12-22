## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 1 (C:1 I:0 M:0)
`G` = `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`

1. [C] (diff) G:730-758. The new redirect deny refuses ordinary pushes that pass at 6b7dd61.
   - Input A: `git push origin feat/x 2>&1 # first push`. `commenters=""`, so `#`, `first` and `push` count as words after the redirect.
   - Input B: a two-line command. Line 1 is `git commit -m "map push -> pull handling" && git push origin feat/x`. The quote-removed pass reads `>` in the message as a redirect and `handling` as a late word. The same segment holds `git` and `push`.
   - Input C: `git commit -m "msg<newline><newline>Co-Authored-By: X <a@b.com>"<newline>git push origin feat/x`. With quotes removed, `>\n` is one shlex token. It resets and then sets `seen`, so `git` is skipped and `push` is late.
   - Effect: "a git push with words after a redirection".
   - Fix:
     - Do not set `seen` when a newline, `;` or parenthesis follows the last `<`/`>` in a punctuation run.
     - End late-word collection at a real comment.
     - Require `push` in git's subcommand position, not anywhere in the words.
     - Add A-C as pass tests and keep the G:2771-2773 denies.

## Evidence
**Round-1 findings**
1. `fixed`, G:898-912 and G:940. In your trace, the `gh api` call matches `CALL` up to `)`. No `api` remains, so `[ -f` and `rm -rf` are not read as fields. Test at `hooks/tests/test-hooks.sh`:2663-2667.
2. `fixed`, G:125. `$'` counts only in unquoted state, so `'passed$'` resolves. Test at :2609.
3. M, hand-written `Created:` residual: listed in the fix report. I did not re-check the plan text.

**False refusals traced by reading**
- These redirect forms pass: `2>&1`, `| tail -5`, `> /tmp/push.log 2>&1`, `2>/dev/null || true`, `&& gh pr create --fill`, `# first push` without a redirect, `echo done > out.txt; git push`.
- `git fetch origin`, `git remote update`, `update-ref refs/heads/x` and `mv notes.md docs/logs/` pass.
- `cp -r .git/logs /tmp/backup` is newly denied in an armed run (G:1031). It is a rare read, so I did not count it.
- All the resolver inputs behave as required. Failing to resolve leaves the command as typed, and the `$BR` push is unchanged.

**Tests**
- Every round-2 bypass line in findings-2 has a deny test (:2626, :2669, :2695, :2713, :2747, :2772).
- Forms e, f and h have pass tests (:2708, :2663, :2776-2788). The approved lease push runs twice (:2784-2788).
- I did not check findings-1 line by line, because it was not in my read list.
- I ran nothing.

**For the execution worker:** in the lease-test checkout, feed inputs A, B and C to `G` with `lease_case ... sess-own ... "${OL}"`. I expect exit 2 now and exit 0 at 6b7dd61.
