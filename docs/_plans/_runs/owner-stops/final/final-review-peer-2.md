Peer: codex (model gpt-6.2-sol, effort medium), role reviewer, 2026-12-22T17:22:04

## Status: DONE_WITH_CONCERNS

Paths are relative to `plugins/agents-core/` unless prefixed with `plugins/` or `scripts/`, or named `CHANGELOG.md`.

| Fix | Result | Evidence |
|---|---|---|
| 1 | Fixed | Seed drops `at pr ready`. `at init` retires the old rule. `seed/settings.json:25`, `lib/at.py:380`, `scripts/tests/test-at.sh:3265` |
| 2 | Partly | Write and read paths check ruling text, but word-start matching misses prefixed forms. `lib/rulings.py:27` |
| 3 | Fixed | Owner grant runs Python with `-I` and adds the plugin library directory explicitly. `hooks/owner-grant.sh:38` |
| 4 | Partly | Status and supervisor count recorded `Awaiting merge:` PRs. Stop hook still permits a prefix match. `lib/pr_merge.py:154`, `lib/sup_workers.py:488`, `hooks/lib/run-open.sh:58` |
| 5 | Partly | Retry skips the bump when the local PR base ref exists. `lib/pr_merge.py:658` |
| 6 | Partly | `gh` receives a timeout, but its one-second floor can overrun the deadline. `lib/pr_merge.py:484` |
| 7 | Fixed | Handoff extracts `deploy` and `publish` from typed owner holds. `plugins/agents-tasks/skills/task-ledger/scripts/maintenance_handoff.py:110` |
| 8 | Partly | Usage counts are separate by kind. Policy limits still come from `push`. `lib/peer.py:293`, `lib/peer.py:313` |
| 9 | Fixed | Spent-gate refusals write a note when run state is available. Guard explains how to retry. New stale-note case below. `lib/peer.py:387`, `hooks/run-guard.sh:690` |
| 10 | Fixed | Cap note takes the run-state setter’s exclusive lock. `lib/peer.py:325`, `plugins/agents-tasks/skills/task-ledger/scripts/task_state.py:172` |
| 11 | Fixed | New driver state records the lower applicable task or repository level. `lib/task_run.py:1172` |
| 12 | Fixed | An immediate nonzero `serve` exit returns 3 and clears the hold. `lib/lease.py:565`, `lib/lease.py:579` |
| 13 | Fixed | Non-HTTP responses report failed health. `lib/lease.py:597` |
| 14 | Fixed | Supervised stop forms describe whole items and exclude code-repo merges. `skills/unattended-run/SKILL.md:238` |
| 15 | Fixed | All three sites reserve rounds past the cap for `at task run`. `skills/execute-plan/SKILL.md:256`, `skills/subagent-protocol/SKILL.md:146`, `skills/execute-plan/references/briefs.md:71` |
| 16 | Partly | Seed and force-push claims updated. Python isolation and cap-note claims remain too broad. `CHANGELOG.md:23`, `CHANGELOG.md:35`, `CHANGELOG.md:56` |

1. [I] (diff) Fix 2, `lib/rulings.py:27` — `Always redeploy to production after a green build` passes under an unrelated class and becomes a standing ruling.
2. [I] (diff) Fix 4, `hooks/lib/run-open.sh:58` — A recorded `Merge pending:` for `/pull/1` satisfies an `Awaiting merge:` line naming only `/pull/12`, prematurely ending a run with committed rows. Confirmed by read-only replay.
3. [I] (diff) Fix 5, `lib/pr_merge.py:664` — A narrow fetch refspec can leave the PR base available through `FETCH_HEAD` only. After push succeeds and PR creation fails, retry runs the bump again.
4. [I] (diff) Fix 6, `lib/pr_merge.py:484` — With `--wait 1`, a first PR read taking 0.8 seconds can leave a second hung read running until roughly 1.8 seconds.
5. [I] (diff) Fix 8, `lib/peer.py:313` — `gates.final.auto_gates: 0` with `gates.push.auto_gates: 1` can still dispatch a final automatic review after a rebase.
6. [I] (diff) Regression, `lib/peer.py:387` — A same-base refusal leaves a cap note that still authorizes a `review cap` stop after a rebase opens a new gate. `hooks/run-guard.sh:419` accepts any historical note.
7. [M] (diff) Fix 16, `CHANGELOG.md:35`, `CHANGELOG.md:56` — A spent review without a run-state destination writes no note. The session-drift hook invokes `bin/at`, which runs Python without `-I`.

`git diff --check` and `python3 -B scripts/build.py --check` passed. Execution worker: run `bash scripts/tests/run-all.sh` after repair. Expected exit 0 with all suites passing.

## Verdict: FAIL
## Findings: 7 (C:0 I:6 M:1)
