## Status: DONE
## Verdict: PASS
Report: docs/_plans/_runs/push-policy/phase-3/re-review-1-security.md
## Categories checked: A01 push/merge access control, A04 consent binding (key, TTL, single use, subagent), A03 command parsing (wrappers, refspec, redirect, quotes), A05 git config/remote edits, A08 grant-store writers and fences, A09 key and notice exposure, A10 fail-closed, LLM06/ASI02 forged consent.

**Round-0 fixes, checked against the current code:**
- **C1 fixed.**
  - `timeout 120 git push origin release/1` and `env git push origin main` now resolve through origin to the repo deny (:334-336).
  - `cd "$X"`, `-c`, scp form and paths now fall to `strict()`, which reads deny (:253-263, git_rules.py:77-82).
  - `strict()` can never be looser than `check(None)`, so a hub allow cannot loosen it.
- **C2 fixed (:212, :405).** `"$B"`, `$'main'`, `main)` and `main>/dev/null` are all denied by `deny_literal`. Finding 1 below reopens this through a new path.
- **C3 fixed for the round-0 payloads.**
  - `printf … | bash …/owner-grant.sh` is denied (:505).
  - `python3 -m grants prompt` and `grants.py prompt` are denied (:510-512).
  - Findings 2-4 below are new spellings that still pass.
- **C4 (#9, pre-existing) partly fixed (:131, :516).** These are now denied: `"git" push`, `(git`, `$(git`, a backtick before git, `bash -c "git push"`, `eval`. The rest is finding 9.
- **Fixed:**
  - I4: userinfo dropped from the key (:266).
  - I5: merge key is the exact PR URL (pr_merge.py:340-351); `--no-ask` added; `park()` refuses over a live entry of another key (grants.py:331-333).
  - I10: `(push|mirror)` (:390).
  - I11: heredoc body read when a code runner reads it (:486).
  - M6: yes removed on the owner's next prompt (owner-grant.sh:26, grants.py:357).
  - M7: `take` is atomic (grants.py:343-347, :293).
  - M8: `-qd` is seen as a delete (:368).
  - Fix D: an earlier remote or config edit makes the push unresolved (:454).
- **Not fixed (follow-ups, both [M]):** M12 and M13, see findings 10-11.

## Findings:
1. [I] (diff) block-dangerous-git.sh:369 — The new redirect skip drops only the `>` token, so the file name after it is read as the refspec. Rare by accident.
   - Payload: on branch `main` with `main: deny`, run `git push origin > out.txt`. The hook checks `out.txt` and allows it. Git then pushes `main`, against the deny.
   - It also wrongly refuses the common `git push origin feat > /dev/null`.
   - Fix: a bare `>`, `>>`, `<` or `N>` token also skips the next token.
2. [I] (diff) block-dangerous-git.sh:505-506 — The read-only-verb exemption covers any line that merely starts with `ls`, `cat`, `rg` and so on. Adversarial forms:
   - `ls $(bash <plugin>/hooks/owner-grant.sh <<< "$J")` runs the script; backtick and `diff <(…)` work the same way.
   - `rg --pre <plugin>/hooks/owner-grant.sh . /tmp/j` also runs it.
   - Either one records a yes.
   - Fix: no exemption when `nested "$line"` is true or the line has `--pre`.
3. [I] (diff) block-dangerous-git.sh:510-512 — Single-command spellings of the yes forgery that pass the fence. Adversarial.
   - `cd <lib> && python3 -Bm grants prompt "$PWD" "$CLAUDE_CODE_SESSION_ID" <<< yes`
   - `python3 -m runpy grants prompt …` (runpy has a CLI; fix C named runpy, but only the call form is fenced)
   - Globs: `python3 grants.p? prompt …` and `bash …/owner-grant.s?`
   - Fix: `-[A-Za-z]*m`, `runpy`, and a glob-word match against the two file names. Paths built from variables stay the accepted residual.
4. [M] (diff) block-dangerous-git.sh:486 — `python3 - \` followed by `<<'EOF'` on the next line puts the runner and the `<<` on different lines. The body is then dropped and `import grants` is not seen. Fix: join backslash-newline lines first, or test the whole command for a runner when it holds `<<`.
5. [I] (diff) git_rules.py:102 — A URL that parses to no identity reads only the `"*"` entry, not `strict()`. Rare; needs an explicit URL.
   - Payload: `git push https://github.com/./acme/code.git release/1` passes a repo deny. curl removes the `/./` segment; this is unverified.
   - Fix: call `strict()` when `repo_identity()` returns None.
6. [M] (diff) block-dangerous-git.sh:263-267 — Every unresolved push uses the key `push|-|<b>`. The owner's yes for `cd "$X" && git push origin main` (repo A) therefore also passes the same form aimed at repo B within 10 minutes. Fix: an unresolved `ask` reads deny and never parks.
7. [M] (diff) owner-grant.sh:35 — A recorded one-use yes is never sent through `at notify`, unlike a phrase grant. A forged yes leaves no trace for the owner. Fix: print a systemMessage when `yes take` uses a yes.
8. [M] (diff) block-dangerous-git.sh:520 — A subagent's `at pr merge URL --task T #--no-ask` passes this check: `--no-ask` sits in the comment, not in the arguments. Impact is low because the key is the exact URL. Fix: match `--no-ask` only as a word before any `#`.
9. [M] (pre-existing) block-dangerous-git.sh:131-132, :334-337, :381 — These forms still skip the push check: `git "push"`, `\git push`, `git -P push`, `bash -c "x; git push"`, `bash -c 'git -C r push'`, `bash <<EOF` with a push in the body, and `echo main | xargs git push origin` (the hook reads only the current branch). All adversarial or rare.
10. [M] (pre-existing) pr_merge.py:299-301, grants store_root — Follow-up (M12): `XDG_STATE_HOME=$t at pr merge` reads a relocated store, so a repo deny there does not apply. Fix: deny `XDG_STATE_HOME=` or `HOME=` before `at pr merge`.
11. [M] (adjacent) block-dangerous-git.sh:322-328 — Follow-up (M13): the stack-lease force push never calls `require_confirmed`. Armed runs only.
12. [M] (pre-existing) residuals — The most common residual is a repo script or make target that pushes (`make release`, `./deploy.sh`); this existed equally before the phase. The other residuals are rare: Codex `agent_id` untested (the same-key yes would only be reused), git aliases, and string-built commands.

Remaining risk, stated plainly: a hostile agent can still forge an `ask` yes in one command with a variable-built path; this is the accepted residual, and findings 2-4 add no extra power beyond it. It can also skip a `deny` rule with `g=git; $g push`. So the `ask` and `deny` rules stop accidental pushes and merges, not a determined agent.

Unverified; checks for the execution worker:
- With rules `{"github.com/acme/code":{"push":{"main":"deny"}}}` and HEAD on `main`, run `hk 'git push origin > out.txt' s0`. Expected: exit=0.
- `hk 'ls $(bash '"$HOOKS"'/owner-grant.sh <<< x)' s0`. Expected: exit=0.
- `hk 'python3 -Bm grants prompt . s <<< yes' s0`. Expected: exit=0.
- `git ls-remote https://github.com/./octocat/Hello-World.git`. Expected: refs listed.

## Tests at risk: none removed. Missing tests: a spaced redirect, `ls $(…owner-grant.sh…)`, `-Bm grants`, and an unparsed URL with a repo deny.
## Summary: PASS. All four round-0 [C] findings are fixed for their stated forms. The new holes (I:4) are rare or adversarial-only forms, no stronger than the accepted residuals; each has a one-line fix and should get it.
## Findings: 12 (C:0 I:4 M:8)