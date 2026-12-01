## Test plan

| Phase 4 check | Lowest layer that proves it | Test (all in `scripts/tests/test-at.sh`, section "supervisor autonomy levels") |
|---|---|---|
| strict: a question outside `Defaults` is escalated, as today | tick prompt unit (`sup_tick._prompt`) and the `at sup escalate` CLI | "levels: at strict no event line carries a level", "...the tick prompt has no level rules (today's prompt)", "...a question outside Defaults is escalated" |
| decide: the same question is answered with `Decision:` text | tick prompt unit (the model writes the answer, so the prompt is the lowest layer we can check) | "levels: at decide the event line carries the level", "...answers a worker question with the Decision: text" |
| decide: an `Owner only:` item is escalated; full: it is decided | escalate CLI | "at decide an Owner only: item is escalated", "...a task without an Owner only: line uses the default line", "at full an Owner only: item is decided, not escalated" |
| full: a data-loss item is escalated | escalate CLI | "levels: at full a data-loss item is escalated" |
| a child whose sibling's code PR is pending is started on that PR's branch | **not built**: needs `sup_workers.py`, which is outside the fence (see Concerns) | none |
| decide: a plain escalation is refused | escalate CLI | "at decide a plain escalation is refused", "... with exit 3"; also "a merge is never escalated" |
| `at pr merge` is in the tick's allowed commands | `sup_guard.decide` unit | "at pr merge (url, --task) is in the tick table; nothing looser" (5 commands: 2 allowed, 3 denied) |
| a task's level overrides the pack's | `grants.level` unit plus the prompt | "a level set on a task overrides the pack's", "the tick prompt shows the task's own level" |
| extra: a failing lookup reads strict (brief: fails to `strict`) | `grants.level` unit | "a failing grant lookup reads strict" |
| extra: `ready --pack` shows the level and merge grant (step 4) | CLI stderr | "ready --pack: prints the pack's level and merge grant", "... and a task whose own grant differs" |

Fixture: one inline fixture of about 10 lines (hub `lv-hub`, profile `lp`, pack `lpk`, tasks LVT-001 with its own `Owner only:` line and LVT-002 without one). The new section adds 68 lines to the test file.

## What changed

Phase 4 is done except one check: a child whose sibling's code PR is pending still gets parked. Fixing that needs `sup_workers.py`, which is outside the fence, so the status is NEEDS_CONTEXT.

- **Level lookup** (`/home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py`): new `level(cwd, task, pack, profile)`. It wraps `effective()`. It returns `strict` when nothing is set and on any error. The time it can take is limited by the existing 5 s git timeouts. It lives in `grants.py` because three supervisor callers share it: the tick, `at sup escalate` and `ready --pack`.
- **Tick** (`sup_tick.py`):
  - New `_levels` reads the level once per task. New `_prompt` builds the prompt.
  - Only an event at `decide` or `full` gets a `"level"` field.
  - `LEVEL_RULES` is added after `TICK_RULES` only when some event has a level. If every event is strict, the prompt is exactly today's.
  - The rules cover: answering with `Decision: … (level X)`, what each level escalates, that a merge is never a question, that a task and its dependants are never held for a merge, and that work stacks with `at pr stack`.
- **Escalation filter** (`sup_ask.py`): new `escalation_refused` and `owner_only_line`.
  - The `Owner only:` line is read from the task's `### Unattended run` section, the way `run-guard.sh` reads it. With no such line, the guard's `DEFAULT_OWNER_ONLY` is used.
  - Data loss reuses `grants.owner_only_match` with the generic "anything that loses data or evidence" item, so it takes the existing `data-loss: <path or command>` form. There is no second vocabulary.
  - A reason that starts with "merge" or "code-repo merge" is refused at `decide` and `full`, as `run-guard` does.
- **Guard** (`sup_guard.py`):
  - `at pr merge <pr-url> --task <task-id> [--wait-max int] [--state state-path]` is now in `DEFAULT_MAIN`.
  - Two new classes: `pr-url`, and `state-path` (an absolute run `state.md`, with no `.` or `..` segment).
  - **Fix to existing code:** `SAFE_RUN` did not include `_`, but `shlex.quote` leaves `_` unquoted. So no unquoted `tasks_manager` path could ever pass the guard. `_` is now allowed; it is not a shell metacharacter.
- **`ready --pack`** (`sup.py`): new `pack_grants` prints `grants:` lines on stderr. Stdout is unchanged.
  - It prints nothing when no grant is set. An existing test requires empty stderr for an unconfigured pack, so the default keeps today's output.
- **`at sup status` shows levels:** Phase 1 already did this through `sup_digest`, which prints the grants in force, levels included. The existing test at the `GA_SUP` line covers it, so no change was needed.
- **Docs:** `sup_state.py` docstring (levels live in the grants store) and `prepare-pack/SKILL.md` (step 6 output, step 7 playback).

## Checks run

- New section run alone (header plus section, in the scratchpad): `test-at: 18 passed, 0 failed`.
- `bash scripts/tests/test-at.sh` once, in full: `test-at: 574 passed, 0 failed` (37 s). The downstream migration cases were skipped because their clone sources are missing on this machine.
- Existing supervisor tests, so strict stays green:
  - test_sup_guard: 25 OK
  - test_sup_tick: 28 OK
  - test_sup_ask: 28 OK
  - test_sup_land: 72 OK
  - test_sup_flow: 5 OK
  - test_sup_state: 18 OK
  - test_sup_topics: 11 OK
  - test_sup_workers: 63 OK
  - test_sup_digest: 22 OK
- test_sup_land failed once on the first version of `pack_grants`, which printed a strict line on stderr. Fixed as described above, then PackReady passed.

## Concerns

1. **The child-stacking check is not built.** Why a child gets parked today:
   - At closeout, `complete-task` keeps a task whose code PR is pending in `_todos/`, with an `Awaiting merge:` line.
   - `at sup land` then refuses it with `no file in _todos_archived/`.
   - `sup_workers._blockers` keeps every dependant blocked until the task has landed or is archived.

   Recommended fix (about 25 lines in `sup_workers.py` plus one test in `test_sup_workers.py`):
   - In `_blockers`, stop counting a blocker when its worker row is `done` and its worktree's run `state.md` has `Merge pending:` PRs with no `Merged:` line.
   - In `worker_prompt`, list those PRs so the child runs `at pr stack <url> --branch <next> --task <child>` first.

   The other option is to let `at sup land` (in `sup.py`, inside the fence) land such a task. I advise against it: it changes what the archive ref means, and nothing defines how `complete-task` would pick the task up again.
2. `escalation_refused` runs inside the profile lock that `sup_ask._run` holds, so its git calls (5 s timeout each) run under the lock.
3. A tick runs in the conf directory, so `at pr merge` from a tick needs `--state`. After `land` has archived a task, its run directory is gone. So in practice the tick's `at pr merge` mostly applies to hub PRs whose run `state.md` still exists.
4. The filter also applies to the owner's chat supervisor. At `decide`, the chat cannot escalate a plain question either.
5. About 230 changed lines in total.

```
## Status: NEEDS_CONTEXT
## Summary: Phase 4 levels built (level lookup, per-level tick rules, escalation filter, at pr merge in the tick table, ready --pack playback); the child-stacking check still needs sup_workers.py, outside the fence
## Concerns: child-stacking needs sup_workers._blockers + worker_prompt (option above); SAFE_RUN now allows `_` (it blocked every tasks_manager path); ready --pack prints no grants line when nothing is set (keeps an existing stderr test green); the filter runs under the profile lock
## Blocking on: approval to edit plugins/agents-core/lib/sup_workers.py and scripts/tests/test_sup_workers.py for the pending-PR blocker rule and the stack hint in the start prompt
## Files changed: plugins/agents-core/lib/grants.py, plugins/agents-core/lib/sup_tick.py, plugins/agents-core/lib/sup_ask.py, plugins/agents-core/lib/sup_guard.py, plugins/agents-core/lib/sup.py, plugins/agents-core/lib/sup_state.py, plugins/agents-tasks/skills/prepare-pack/SKILL.md, scripts/tests/test-at.sh
## Not checked: run-all.sh and build.py --check were not run (brief: sup tests only; no generated source touched); no live claude tick, so how the model follows LEVEL_RULES is untested
```
Report: docs/_plans/_runs/owner-grants-and-merge/phase-4/report.md