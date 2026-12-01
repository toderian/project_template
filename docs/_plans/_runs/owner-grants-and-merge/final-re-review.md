## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 2 (C:1 I:0 M:1)
1. [C] plugins/agents-core/hooks/block-dangerous-git.sh:439-443 — the narrowed rule opens a merge path with no grant. The old hook (26178d4) denied each of these in an armed session (rc=2). The new hook lets them all through (rc=0):
   - `G=gh; A=pr; B=merge; $G $A $B 1`
   - `c="gh pr mer"; $c"ge" 1`
   - `c="gh pr mer"; "$c"ge 1`
   - `a=g; b=h; $a$b $c $d 1`

   Why they pass: the merge words sit in assignment segments or inside a variable, and VAR_CMD_HIT only checks the segment of the command word. Fix: keep the hit when the command word's variable is assigned in the same command, or when a merge word stands as a whole word anywhere in the command. ORCH_A, ORCH_B, `$VIRTUAL_ENV` and `${AT}` still pass under either rule. Pin all four commands as deny tests.
2. [M] block-dangerous-git.sh:448 (item 9, related class): `echo "mutation{${m}PullRequest…}" | gh api graphql -F query=@-` passes, and so does a heredoc fed to `query=@-`. Both old and new hooks let it through, so the fix did not open it. It is the same class as the `-F query=@file` the state.md ruling accepted. Please name `@-` in that residual.

## Evidence
- Item 1, fixed. `kind(pr)` runs again after every view (pr_merge.py:314). `--match-head-commit` (:338) uses that same `pr` dict, so files and headRefOid come from one gh response. A push after the last view is refused by GitHub. More than 100 files means `complete` is False, so the PR is not hub (fails closed). Test `…/31` with `31.next`: code refusal, no merge call.
- Item 2, fixed. `verified` (pr_merge.py:197): a PASS counts only if its heading time is newer than the head. No time, or no head date, is refused. Residual: an agent can forward-date the heading, the same as the state.md path.
- Item 3, partly fixed. False positives are gone; my probe passed both `grep 'a\|b'; ${AT}` and `echo "x | y" | "$VIRTUAL_ENV/bin/python"`. Earlier forgeries still deny, also quoted and backslashed (`$c "p"r me"rge"`, `$X p\r m\erge`, `${G} "p""r" merge`). Regression: finding 1.
- Item 4, fixed. run_watch.py:53 and the `send` change: failures are counted per event, marked sent at 3, and `once=False` is untouched.
- Item 5, fixed. grants.py:191 warns and still writes the mark. If ls-files fails, only the warning is lost.
- Item 6, fixed. run-guard.sh:309 matches at.py:1718 (`grant <ID>: merge allowed; level <x>`). A revoke shows `merge not granted`, which does not match.
- Item 7, fixed. kind_before_view (:284): a marked repo is hub, the ledger's own repo stays unknown, any other repo is code. `Run.pending` keeps `-` lines only for a full URL that has no `Merged:` line. parse_pending is unchanged, so `-` never reaches stack hints or sup_workers.
- Item 8, fixed. run-guard checks `code-repo merge` first, then owner-only, then the merge word, then the PR URL. Two new typed tests cover it.
- Item 9, fixed. The script reads the command from argv and its heredoc is quoted (`<<'PY'`), so there is no injection. A shlex error, a missing python3 or a crash sets `MERGE_HIT` (fails closed). It runs no subprocess, and its time grows only with the command length. My probe denied `-fquery=$Q`, `--field`, `-f query\=$Q`, an unterminated quote and `$'…'`.
- Item 10, fixed. :487 is anchored to the whole segment. It denies `--auto --no-auto main`, `-a main` and `--auto origin`, and allows the `-C` and `cd &&` forms.
- Tests: test-hooks 663/0, test-at 603/0, test_run_watch 45 OK.
- Consequences:
  1. Callers: `Run.pending` has two, refuse :380 and cmd_status :399; both are fine with `-` lines.
  2. Helpers relied on: `hub_marked("")` returns False; describe/effective formats checked.
  3. New write path: a `Merge pending: <url> - <gate>` line plus one notice; the gate text is sanitised.
  4. Same invariant, other path: the variable fence (finding 1) and stdin graphql (finding 2).
  5. Failure paths: a notify that keeps failing is logged once after 3 tries; a gh failure is written as a refusal.
  6. Tests that fail on the old bug: the `31.next` code file, the `09:00Z` PASS, `--auto --no-auto`, the one-word built mutation. Missing: the four deny tests in finding 1.

Report: docs/_plans/_runs/owner-grants-and-merge/final-re-review.md