## Status: DONE
## Verdict: PASS
## Findings: 7 (C:0 I:2 M:5)

All nine rows are fixed. No critical regression. I ran no tests; the "fails without fix" column comes from reading the code.

| Row | State | Where | Test fails without the fix |
|---|---|---|---|
| 1 | fixed | `hooks/lib/run-open.sh:49-64`, `lib/pr_merge.py:183` | **no** (I1) |
| 2 | fixed | `lib/pr_merge.py:478-481` | yes, both tests. Timeouts stay within 1 to 60 s; `--wait 0` and no `--wait` get 60 s |
| 3 | fixed | `lib/rulings.py:43-52` area (`REFUSED_RE`, `_refused`) | yes |
| 4 | fixed | `lib/peer.py:310-322` | yes (`final: 0`, `push: 1`) |
| 5 | fixed | `lib/peer.py:345-347,367-368,417` | yes. `run-guard.sh:419` and `sup_ask.py:492` do not match `passed`. See I2 |
| 6 | fixed | `scripts/tests/test_review_policy.py:662-664` | assertion restored |
| 7 | fixed | `lib/lease.py:581-583` | yes; no new signalling |
| 8 | fixed | `CHANGELOG.md`, `peer-check.md:90-92` | prose (M3) |
| 9 | fixed | `lib/at.py:753-761` | yes |

Row 1 cases: a prefix URL no longer matches. Trailing punctuation or slash is stripped. A query or fragment URL never counts, so the run stays open. With two `Awaiting merge:` lines, the recorded one wins and the run reads as finished, as before this round.

Row 9 patterns run on **every line of `AGENTS.md`** (`at.py:808-828`), not only `## Autonomy and git`. The seed's "push" lines are clean.

No test was deleted or loosened. The changed expectations (`reached` to `passed`, the "emergency" example) follow the new behaviour.

**[I] `hooks/tests/test-hooks.sh:2542-2548` (diff)**
- Input: `state.md` holds only `PR:` lines.
- Effect: `pending_merge_urls` ignores `PR:` lines, so the old substring code also passes both new checks. Reverting row 1 stays green.
- Fix: in the prefix case, write `Merge pending: https://github.com/a/code/pull/1 br gate` to `state.md`. The old code then exits 0.

**[I] `lib/peer.py:345` with `:405` (diff), follow-up, not critical**
- Input: one run state serves two branches or repos. X's gate is spent and noted, then Y opens a gate of the same kind.
- Effect: X's note becomes `passed`. `row["noted"]` stops X from writing it again, so a `review cap` stop for X is sent back.
- Fix: decide whether to append from the live line in `state.md`, not from `noted`.

**[M] `lib/rulings.py` `REFUSED_RE` (accepted false refusals)**
- `drop`: "dropdown", "backdrop", "dropped".
- `token`: "tokenizer", "design tokens", "token budget".
- `merg`: "emerge", "emergency".
- `secret`: "secretary". `wipe`: "swipe".

**[M] `skills/ask/SKILL.md:97`**
- Input: a ruling about "dropdown" or "token".
- Effect: it is refused, but the doc lists only five subjects.
- Fix: add delete/drop/secret/token/password/force-push.

**[M] `skills/subagent-protocol/references/peer-check.md:90`**
- Effect: "Every refusal" omits "when a run state is found" and that the note is written once per gate row.
- Fix: add both.

**[M] `lib/pr_merge.py:481`**
- Input: a PR merged in the last interval, and `gh` takes over 1 s on the final read.
- Effect: it still reads as pending.
- Fix: raise the floor for the final read.

**[M] `hooks/lib/run-open.sh:61`**
- Input: another PR's URL inside the gate text of a `Merge pending:` line.
- Effect: it now counts as recorded.
- Fix: take only field 3 of those lines.

Report covers `<integration checkout>`; paths above are under `plugins/agents-core/` unless they start with `scripts/` or are `CHANGELOG.md`.
