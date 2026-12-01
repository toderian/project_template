## Test plan

| Phase 4 check | Lowest layer that proves it | Test(s) |
|---|---|---|
| strict: a question outside `Defaults` is escalated, as today | tick prompt unit (`sup_tick._prompt`) and the `at sup escalate` CLI | test-at.sh: "levels: at strict no event line carries a level", "...the tick prompt has no level rules (today's prompt)", "...a question outside Defaults is escalated" |
| decide: the same question is answered with `Decision:` text | tick prompt unit (the model writes the answer, so the prompt is the lowest layer we can check) | "levels: at decide the event line carries the level", "...answers a worker question with the Decision: text" |
| decide: an `Owner only:` item is escalated; full: it is decided | escalate CLI | "at decide an Owner only: item is escalated", "...a task without an Owner only: line uses the default line", "at full an Owner only: item is decided, not escalated" |
| full: a data-loss item is escalated | escalate CLI | "levels: at full a data-loss item is escalated" |
| a child whose sibling's code PR is pending is started on that PR's branch, not parked | `sup_workers` unit (`_blockers`, `next_tasks`, `worker_prompt`) | test_sup_workers.py: `test_a_done_blocker_whose_code_pr_waits_for_the_owner_frees_its_child_which_starts_stacked_on_the_pr` |
| decide: a plain escalation is refused | escalate CLI | "at decide a plain escalation is refused", "... with exit 3", "... and the refusal names the owner's way back", "a merge is never escalated" |
| `at pr merge` is in the tick's allowed commands | `sup_guard.decide` unit | "at pr merge (url, --task) is in the tick table; nothing looser" (5 commands: 2 allowed, 3 denied) |
| a level set on a task overrides the pack's | `grants.level` unit plus the prompt | "a level set on a task overrides the pack's", "the tick prompt shows the task's own level" |
| extra: a failing lookup reads strict (the brief requires it) | `grants.level` unit | "a failing grant lookup reads strict" |
| extra: `ready --pack` shows the level and merge grant (step 4) | CLI stderr | "ready --pack: prints the pack's level and merge grant", "... and a task whose own grant differs" |

Fixtures:
- test-at.sh: one inline fixture of about 10 lines (hub `lv-hub`, profile `lp`, pack `lpk`, LVT-001 with its own `Owner only:` line, LVT-002 without one). The section adds 69 lines.
- test_sup_workers.py: an inline `state.md` of 2 lines. The test adds 18 lines.

## What changed

All of Phase 4 is built now, including the child-stacking check that was blocked last round.

- **Level lookup** (`/home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py`): new `level(cwd, task, pack, profile)`. It wraps `effective()`, so a task's level overrides its pack's, and the pack's overrides the profile's. It returns `strict` when nothing is set and on any error. The time it can take is limited by the existing 5 s git timeouts. It lives in `grants.py` because three supervisor callers share it: the tick, `at sup escalate` and `ready --pack`.
- **Tick** (`sup_tick.py`):
  - New `_levels` and `_prompt`. Only an event at `decide` or `full` gets a `"level"` field.
  - `LEVEL_RULES` is added after `TICK_RULES` only when some event has a level. If every event is strict, the prompt is exactly today's.
  - The rules cover: answering with `Decision: … (level X)`, what each level escalates, that a merge is never a question, that work stacks with `at pr stack`, and that hub PRs merge at every level.
- **Escalation filter** (`sup_ask.py`): new `escalation_refused` and `owner_only_line`.
  - The `Owner only:` line comes from the task's `### Unattended run` section, read the way `run-guard.sh` reads it. With no such line, the guard's `DEFAULT_OWNER_ONLY` is used.
  - Data loss reuses `grants.owner_only_match` with the generic "anything that loses data or evidence" item, which takes the existing `data-loss: <path or command>` form. There is no second vocabulary.
  - A reason that starts with "merge" or "code-repo merge" is refused at `decide` and `full`.
  - As you asked, the refusal now ends with: "The owner can still be asked directly in the chat, or set `autonomy strict` for the task".
- **Child stacking** (`sup_workers.py`):
  - New `pending_merges(profile, task)`: when a task's worker row is `done`, it reads the unmerged `Merge pending:` PRs from that worker's run `state.md`, the same way `pr_merge.Run.pending` does.
  - `_blockers` no longer counts such a blocker, so `next_tasks` offers the child and `start-worker` accepts it.
  - New `stack_hint` adds to `worker_prompt` each pending PR of the child's blockers. The text tells the child to run `at pr stack <url> --branch <next> --task <child>` before changing code in that repo, and to open its PR on the pending branch.
  - An unreadable file, a merged PR or a worker that is not done keeps today's blocking. `at sup land` and the meaning of the archive are unchanged.
- **Guard** (`sup_guard.py`):
  - `at pr merge <pr-url> --task <task-id> [--wait-max int] [--state state-path]` is now in `DEFAULT_MAIN`.
  - Two new classes: `pr-url`, and `state-path` (an absolute run `state.md`, with no `.` or `..` segment).
  - **Fix to existing code:** `SAFE_RUN` did not include `_`, but `shlex.quote` leaves `_` unquoted. So no `tasks_manager` path could ever pass the guard. `_` is now allowed; it is not a shell metacharacter.
- **`ready --pack`** (`sup.py`): new `pack_grants` prints `grants:` lines on stderr. It prints nothing when no grant is set, because an existing test requires empty stderr for an unconfigured pack.
- **`at sup status` shows levels:** Phase 1 already did this through `sup_digest`, which prints the grants in force, levels included. The existing test at the `GA_SUP` line covers it.
- **Docs:** `sup_state.py` docstring and `prepare-pack/SKILL.md` (step 6 output, step 7 playback).

## Checks run (real output)

- `python3 scripts/tests/test_sup_workers.py`: `Ran 64 tests ... OK` (the new test included).
- `bash scripts/tests/test-at.sh`: `test-at: 575 passed, 0 failed`. The downstream migration cases were skipped because their clone sources are missing on this machine.
- Other supervisor tests, all OK:
  - test_sup_ask: 28
  - test_sup_tick: 28
  - test_sup_guard: 25
  - test_sup_land: 72
  - test_sup_flow: 5
  - test_sup_watch: 54
  - test_sup_state: 18
  - test_sup_digest: 22
- Last round, test_sup_land PackReady failed once on the first version of `pack_grants`, which printed a strict line on stderr. Fixed as above.
- About 288 changed lines across 10 files (target was about 300).

## Concerns

1. `escalation_refused` runs inside the profile lock that `sup_ask._run` holds, so its git calls (5 s timeout each) run under the lock.
2. A tick runs in the conf directory, so `at pr merge` from a tick needs `--state`. After a task is archived, its run directory is gone. So in practice the tick's `at pr merge` mostly applies to hub PRs whose run `state.md` still exists.
3. `pending_merges` reads `state.md` from the worktree in the done worker's row (`cwd`). If that worktree is removed before the PR merges, the blocker blocks again, as it does today.

```
## Status: DONE_WITH_CONCERNS
## Summary: Phase 4 built: level lookup (strict by default and on error), per-level tick rules, escalation filter with the owner's way back, at pr merge in the tick table, ready --pack playback, and a done blocker whose code PR is pending no longer blocks: its child starts with an at pr stack hint
## Concerns: SAFE_RUN now allows `_` (it blocked every tasks_manager path); the escalation filter runs under the profile lock; the tick's at pr merge needs --state; a removed blocker worktree brings back today's blocking
## Files changed: plugins/agents-core/lib/grants.py, plugins/agents-core/lib/sup_tick.py, plugins/agents-core/lib/sup_ask.py, plugins/agents-core/lib/sup_guard.py, plugins/agents-core/lib/sup.py, plugins/agents-core/lib/sup_state.py, plugins/agents-core/lib/sup_workers.py, plugins/agents-tasks/skills/prepare-pack/SKILL.md, scripts/tests/test-at.sh, scripts/tests/test_sup_workers.py
## Not checked: run-all.sh and build.py --check not run (brief: sup tests only; no generated source touched); no live claude tick, so how the model follows LEVEL_RULES and stack_hint is untested
```
Report: docs/_plans/_runs/owner-grants-and-merge/phase-4/report-2.md