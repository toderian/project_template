## Status: DONE_WITH_CONCERNS

`at pr status --wait` and `at pr ready` are in place, with all corrections and the addendum applied. Nothing is committed.

## Test plan

All rows are in `scripts/tests/test_pr_flow.py`: 23 tests, temporary git repositories, stub `gh`, no fixtures.

| Behaviour | Tests |
|---|---|
| Wait outcomes | `Status`: all merged (one `Merged:` per PR), `PR:` line alone, timeout, closed, unknown state, `gh` failure, nothing recorded, unchanged without `--wait` |
| Ship steps | every step plus a second run, draft marked ready, rerun after a partial run, dry run without fetch |
| Refusals | rules ask, missing review stamp, missing check stamp, upstream on base never pushed, merge conflict, failed check, dirty tree, no list, foreign repo, unknown step or key |
| PR fields | title and body, stacked base |

## Changes by criterion

Paths are under `plugins/agents-core/lib/`.

- **Wait** (`pr_merge.py:423`): `--wait S [--interval S]` polls `Merge pending:` and `PR:` URLs. It writes `Merged: <url> <sha> <time>` to `state.md`. Without `--wait`, behaviour is unchanged.
- **Ready** (`pr_merge.py:480-654`): runs the list and never calls `gh pr merge`. It also adds `PR: <url>` to `state.md`.
- **Push**: always goes through `block-dangerous-git.sh`, so git rules, push policy and both stamps apply. A refusal gives the hook's reason and the owner's command.
- **Schema** (`check.py:65`, `check.py:143`): unknown steps and keys are errors that name them.
- **Help** (`at.py`, `pr` parser only): says a worker runs `ready`, not the coordinator.

| `status` exit | Without `--wait` | With `--wait` |
|---|---|---|
| 0 | nothing pending | all merged |
| 3 | pending, including a `gh` failure | still pending at timeout; or one stderr line for closed, unknown state, `gh` failure or no PR recorded |
| 1 / 2 | error / usage | same |

`ready` exits 0, or 3 with one `at pr ready: <step>: <reason>` line.

## `ship` schema

```json
"ship": [{"step":"merge-base"}, {"step":"bump","run":"<cmd>","timeout_minutes":5},
         {"step":"check"}, {"step":"push"}, {"step":"pr","base":"develop","draft":false}]
```

The list is optional, and each step appears at most once.

**What already existed:** the 1.34.0 "ship checklist" is only prose (a seed comment that `git-discipline` follows). It has no schema or checks in code, and `pr_merge.py` near 399-417 is refusal recording. So the `ship` list is new. The `check` step reuses `check.run`, and `push` reuses the hook.

## Corrections

- **Applied:** all five from the architecture review and all three from the addendum. The addendum removes the `doctor` warning, which supersedes correction 5.
- **Reverted:** `at pr wait`, `at pr note`, the `Awaiting merge:` writer, both `doctor` changes and their tests.

## Checks

| Check | Result |
|---|---|
| `python3 scripts/tests/test_pr_flow.py` | exit 0, 23 tests |
| `bash scripts/tests/test-at.sh` | exit 0, 840 passed, 0 failed |
| `python3 scripts/tests/test_check.py` | exit 0, 21 tests |
| `python3 scripts/build.py --check` | exit 0 |

`git diff --stat`:
```
 plugins/agents-core/lib/at.py       |   6 +-
 plugins/agents-core/lib/check.py    |  36 ++++-
 plugins/agents-core/lib/pr_merge.py | 292 +++++++++++++++++++++++++++++++++---
 scripts/tests/run-all.sh            |   1 +
```
Untracked: `scripts/tests/test_pr_flow.py` (353 lines). I appended nothing to `test-at.sh`.

## Needed outside my fence (P8)

- The seed `settings.json` allows `merge|stack|status` but probably not `at pr ready`. Add `Bash(at pr ready:*)`.
- `execute-plan` and `complete-task` should use `at pr status --wait` and `at pr ready`.

## CHANGELOG draft

- `at pr status --wait S` waits until a run's pull requests are merged.
- `at pr ready` runs an optional `ship` list from `.agents/checks.json`: merge the base, bump, check, push, open or ready the pull request.
- Its push passes the same gates as an agent's push, and it never merges a pull request.

## Guesses

- The run state has no base-branch field, so I used the third column of this branch's `Stack:` line. An open PR's own base wins over everything.
- `--wait` has no upper limit. The default interval is `AT_PR_POLL_SECONDS`, else 20 s.
- If the upstream is the base or default branch, the push goes to the branch's own name.
- The bump commit message is `chore: bump version`.
- The body and default title skip merge commits.

## Concerns

- `bump` commands must be idempotent, or a rerun bumps twice.
- One transient `gh` error ends `--wait`, as the correction specified.
- On an "ask" rule the hook records a pending request. After the owner's plain yes, rerunning `ready` pushes. Without that yes it never does.
- `plan` says `at pr wait`, `at pr note` and a `doctor` warning; its Interfaces table, P3 and P4 need updating. P3 must accept a job running `at pr status --wait`.

## Blocking on
Nothing.

## Files changed
In `<p4 lane>`:
- `plugins/agents-core/lib/pr_merge.py`
- `plugins/agents-core/lib/check.py`
- `plugins/agents-core/lib/at.py`
- `scripts/tests/run-all.sh`
- `scripts/tests/test_pr_flow.py` (new)

## Not checked
`run-all.sh` (as instructed), a real GitHub `gh`, and Codex sessions.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-4/report.md
