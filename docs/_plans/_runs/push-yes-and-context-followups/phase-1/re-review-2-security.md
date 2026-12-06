Verdict: PASS, 0 blocking

## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control (owner-yes gate), A04 insecure design (how the yes binds to a ref), Agentic identity and tool misuse, LLM01 (the agent picks the ref names)
## Findings:
1. [M] (diff) plugins/agents-core/lib/grants.py:352 — the class is not fully closed. Only the listed words are removed, so a word from a multi-word yes such as "do" in "do it" still works as a ref name. The agent can add `refs/tags/do` to the push (block-dangerous-git.sh:276). "yes do it" then counts as a named yes and releases a stale entry for 30 minutes. Without that ref the same prompt is no yes at all (line 354). The same works for any other word the agent guesses, such as `thanks` ("ok thanks") or `now` ("yes now"). This is not finding 1 reopened: every filler and yes word named in the finding is removed now. Fix: also remove each word of a multi-word yes word (`{w for y in YES_WORDS for w in y.split()}`). Accept the guessed-word residual and record it in the plan.
2. [L] (diff) scripts/tests/test_git_rules.py:196-200 — the new test only covers `it`. Add cases for `release`, `RELEASE`/`It` (mixed case), a ref equal to a yes word (`ok`) and `vendor`.
3. [L] (pre-existing) grants.py:356 — a named yes needs only one parked ref. Suppose the owner says something unrelated and the agent then parks again with the same branch plus a new tag. "yes push master" then releases the push with the new tag. This is the same issue as Q2 and finding 4 of the last review.

## Answers
- **Q1: closed for its stated cause.** At grants.py:352 the names are lowercased and then the `YES_FILLER` words (line 339) and the yes words (line 272) are removed. So refs `It`, `RELEASE`, `Push`, `please`, `ok`, `Yes`, `go` and `sure` never count as a name.
  - `vit` and `vendor` keep only their full name, because `re.match(r"v\d")` fails on them. `v1` gives `v1` and `1`. Neither form is filler.
  - `V1.0` with a capital V is not stripped. The match is case-sensitive, which only makes matching stricter.
  - Prompt words lose `,.!` at both ends (line 348) and ref names do not. A ref like `it,` or `!it` therefore can never be named, which is the safe direction.
- **Q2: no cross-release.** Ref `v1.28.0` gives the names `v1.28.0` and `1.28.0`. Ref `v1.28.0-rc1` gives `v1.28.0-rc1` and `1.28.0-rc1`. Matching is exact token equality, so "yes push 1.28.0" against the rc1 entry returns None (line 354). The entry is then marked stale and nothing is released.
- **Q3: the guard is correct.** At line 372 the entry is dropped when there is no owner, the PID differs, the PID is 0 or the entry is older than `REF_TTL`. A missing `ts` gives a huge age, so that entry is dropped too. "Recorded" (line 390) is printed only after the grant is written with the same ancestor and a fresh `ts`. `yes()` and `_live` (line 309) then accept it within `YES_TTL` for the same key. Every owner prompt deletes an earlier grant (line 367). I found no path that prints "Recorded" without a usable grant, and none that leaves a grant usable after it should end. One nit: `harness_pid()` runs `ps` twice in one check. The worst case is a dropped entry, which fails closed.
- **Q4: no new path.**
  - An empty name set makes every yes a bare yes. A stale entry then gets only the "Parked:" line (line 382-384).
  - A ref cannot become filler after the strip: the rest starts with a digit, and no filler word contains one.
  - A ref equal to a yes word is removed. "yes ok" is then no yes at all and only marks the entry stale.

## Tests at risk: none

## Summary: finding 1 is closed as specified and nothing new blocks. One advisory gap is left: a word from a multi-word yes ("do") or any other word the agent guesses can still be used as a tag name.

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-1/re-review-2-security.md

## Status: DONE