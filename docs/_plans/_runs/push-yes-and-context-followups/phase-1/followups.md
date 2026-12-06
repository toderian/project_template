# P1 followups (open advisories after fix round 2)

Sources: review.md (spec and quality), review-security.md, re-review-2-security.md.

- review.md 1 (fixed in fix 2): the pid guard in `answer()` when `harness_pid()` is 0. Closed.
- review.md 2: the grants module is over the plan's +35 shape (net +37 at first review); justified by the stale marker and the `REF_TTL` path. Noted in state.md.
- review.md 3: the implementer report wrongly said a bare tag is not recognised; `block-dangerous-git.sh:413` reads it as a branch and a yes naming it matches. No action.
- review.md false accept: "go to master" is accepted as a named yes (`go` is a yes word, `to` is filler). Rare; a bad accept releases only a push the owner was just asked about. Do not fix.
- review.md minor: the `# P1` comment in `test-hooks.sh` is plan-id noise.
- review-security.md 1 (fixed in fix 2): filler-word ref names. Closed.
- review-security.md 2 (fixed in fix 2): pid 0 guard. Closed.
- review-security.md 3: the "no" list misses "nah", "not now", "hold", "abort" and the curly "don’t"; they only mark the entry stale, and a named yes can still release it within 30 min. Accepted.
- review-security.md 4 (pre-existing): the key holds the remote, target branch and tags but not the source ref or commit (`git push origin evil:master` has the key of `git push origin master`); a bare yes binds to whatever was parked last and the agent can re-park the same key. The owner's only signal is the `Recorded: one-use yes for <key>` message.
- re-review-2-security.md 1 [M]: agent-chosen ref names. A word from a multi-word yes ("do" in "do it") or a guessed word (`thanks`, `now`) can be added as a tag, so "yes do it" counts as a named yes and releases a stale entry for 30 minutes. Fix if wanted: also remove each word of a multi-word yes word from `names`. Guessed-word residual accepted.
- re-review-2-security.md 2 [L]: the filler-word test covers only `it`; add `release`, mixed case (`RELEASE`, `It`), a ref equal to a yes word (`ok`) and `vendor`.
- re-review-2-security.md 3 [L] (pre-existing): a named yes needs only one parked ref, so a re-park with the same branch plus a new tag is released by "yes push master".
- re-review-2-security.md nit: `harness_pid()` runs `ps` twice in one check; fails closed.

Note: `phase-1/review.md` did not exist on disk; it was saved verbatim from the reviewer's final reply before this commit.
