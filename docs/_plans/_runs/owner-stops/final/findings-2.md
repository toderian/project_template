# Final repair, round 2 (last): findings merged by site

Sources, in this directory: `final-re-review-1.md` (R), `final-review-peer-2.md` (P). Rows 1, 3, 7, 9 to 15 of
`findings-1.md` are fixed. Paths are under `plugins/agents-core/` unless a path starts with another directory.

## Fix

| # | Site | Finding | Source | Lane |
|---|---|---|---|---|
| 1 | `hooks/lib/run-open.sh:58` | The recorded-URL check is a substring match: a recorded `…/pull/1` satisfies `Awaiting merge: …/pull/12`. Extract the URL, strip trailing punctuation, compare whole lines | R1, P2 | pr |
| 2 | `lib/pr_merge.py:479-488` | `--wait S`: after the last sleep the remaining time is ≤ 0 and every read is skipped, so a pull request merged in the last interval reads as pending; `--wait 0` gives `gh` 1 s where it had 60 s | R2, P4 | pr |
| 3 | `lib/rulings.py:27` | "Always redeploy to production after a green build" passes under an unrelated class: the stems match whole words only | P1 | settings |
| 4 | `lib/peer.py:313` | `gates.final.auto_gates: 0` beside `gates.push.auto_gates: 1` still dispatches an automatic final review | P5 | review |
| 5 | `lib/peer.py:387`, `hooks/run-guard.sh:419` | A cap note written for a refusal stays valid after a rebase opens a new gate, so a `review cap` stop is accepted although a gate can open | P6 | review |
| 6 | `scripts/tests/test_review_policy.py:676` | The repair deleted the only assertion of the `auto gates off` note | R6 | review |
| 7 | `lib/lease.py:577-579` | A serve command such as `helper & false` fails, the lease is released, and `helper` keeps running | R5 | lease |
| 8 | `CHANGELOG.md:35,56`, `skills/subagent-protocol/references/peer-check.md:90-91` | The `-I` claim must name the hooks that call `bin/at`; the cap note is written for every refusal of a spent gate when a run state is found, with the reason | R3, R4, P7 | prose |

## Ruled, not fixed (follow-ups)

| Finding | Source | Why |
|---|---|---|
| With a narrow fetch refspec the pull-request base may exist as `FETCH_HEAD` only, and a retry of `at pr ready` after a failed pull-request creation bumps again | P3 | an unusual clone shape; the common case is fixed and tested |
| With `--wait 1` a second hung read can overrun the deadline by up to the 1 s floor per pull request | P4 | bounded; the floor keeps the read at the deadline |
