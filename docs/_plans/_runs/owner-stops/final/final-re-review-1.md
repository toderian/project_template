## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 6 (C:0 I:2 M:4)

I ran no tests; the "Test" column is judged by reading the code. Paths are under `plugins/agents-core/` unless they start with `scripts/` or `CHANGELOG.md`.

| Row | State | Where | Test fails without fix |
|---|---|---|---|
| 1 | fixed; no leftover "seed allows" text found | `seed/settings.json:26`, `lib/at.py:382,479` | yes |
| 2 | fixed | `lib/rulings.py:27,33` | yes |
| 3 | fixed | `hooks/owner-grant.sh:36-38` | no new test |
| 4 | **partly** (finding 1) | `hooks/lib/run-open.sh:57-58`, `lib/pr_merge.py:177` | yes; prefix case untested |
| 5 | fixed | `lib/pr_merge.py:658-668` | yes |
| 6 | **partly** (finding 2) | `lib/pr_merge.py:479-488` | yes |
| 7 | fixed for the form with a reply | `maintenance_handoff.py:110` | yes |
| 8 | fixed. A pre-change `final` auto row counts as `push`; only unreleased builds wrote one | `lib/peer.py:293-307` | yes |
| 9 | fixed in code (finding 4) | `lib/peer.py:378-389` | yes |
| 10 | fixed | `lib/peer.py:319-333` | yes |
| 11 | fixed | `lib/task_run.py:1157-1191` | yes |
| 12 | fixed (finding 5) | `lib/lease.py:565-584` | yes |
| 13 | fixed | `lib/lease.py:597` | yes |
| 14 | fixed; matches `escalation_refused` and `owner_acts` | `skills/unattended-run/SKILL.md:235-248` | prose |
| 15 | fixed; touched files agree | `skills/execute-plan/SKILL.md:256` | prose |
| 16 | **partly** (finding 3) | `CHANGELOG.md:56` | prose |

1. **[I]** `hooks/lib/run-open.sh:58` (row 4)
   - Input: `state.md` records `Merge pending: …/pull/1`. The task file has only `Awaiting merge: …/pull/12`, which was never recorded. All phases are committed.
   - Effect: `grep -qF` matches `/pull/1` inside `/pull/12`, so the run ends on an unrecorded URL.
   - Fix: extract the URLs from the `Awaiting merge:` lines, strip trailing punctuation, and compare with `grep -qxF`.

2. **[I]** `lib/pr_merge.py:479-482` (row 6, introduced by the repair)
   - Input A: `--wait 30`, default interval 20. After `sleep(min(interval, remaining))` reaches the deadline, `left <= 0`, so every PR is skipped.
   - Effect A: the final read is gone. A PR merged in the last interval reads as pending, exit 3. With `--wait` at or below the interval, only the first read happens.
   - Input B: `--wait 0`, and `gh` takes 1.5 s. `left` is negative, so the timeout is 1 s.
   - Effect B: exit 3 with "did not answer in 1 s". At `cac66cf` the call had 60 s.
   - Fix: use `left = 60 if not wait`. Skip only when clearly past the deadline (for example `left < -0.5`), so the read at the deadline still runs.

3. **[M]** `CHANGELOG.md:56` (row 16)
   - "Every hook's Python runs with `-I`" is still false. `hooks/resource-lease.sh:44` and `hooks/session-drift.sh:23` call `bin/at`, which runs `python3` without `-I`.
   - Effect: readers assume those two hooks ignore `PYTHONPATH`; they do not.
   - Fix: name the exception. The `bin/at` code itself stays as ruled.

4. **[M]** `skills/subagent-protocol/references/peer-check.md:90-91` (row 9)
   - The text still says the note is written only when auto gates are used or off, with only those two reasons.
   - Effect: after "base not moved" or "strict run", an agent following this text expects no note.
   - Fix: say every refusal of a spent gate writes `(<reason>)`.

5. **[M]** `lib/lease.py:577-579` (row 12)
   - Input: `serve: "helper & false"`.
   - Effect: the lease is released, but `helper` keeps running because the process group is not killed.
   - Fix: kill the group on the failure path.

6. **[M]** `scripts/tests/test_review_policy.py:676` (deleted assertion)
   - The repair removed the only check of the `auto gates off` note.
   - Effect: a wrong reason for `auto_gates: 0` now passes the tests.
   - Fix: assert it on a fresh gate row, one with no earlier `noted` entry.

No other test was loosened in a way that hides a fault. I found no critical regression.
