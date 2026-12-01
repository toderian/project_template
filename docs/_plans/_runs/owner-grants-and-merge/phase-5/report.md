## Test plan

| Check (plan Phase 5 + brief) | Lowest layer that proves it | Test name(s) in `plugins/agents-core/hooks/tests/test-hooks.sh` |
|---|---|---|
| Supervised worker at `decide`, `BLOCKED owner: x`: sent back with the `at sup ask` hint | hook (run-guard.sh with a real grant store and sup profile) | `typed: supervised at decide, BLOCKED owner: x is sent back with the at sup ask hint` |
| `BLOCKED owner-only: release` at `decide`: let through | hook | `typed: supervised at decide, BLOCKED owner-only: release (on the task's line) is let through` |
| At `decide`, an item that is not on the task's line: sent back | hook | `typed: supervised at decide, an item not on the line is sent back` |
| A merge reason under a supervisor: gets the `at pr stack` hint and the `at sup ask` hint | hook | `typed: supervised at decide, a merge gets the at pr stack and the at sup ask hints` |
| At `full`, an Owner only item is sent back (the tick decides it, D5) and the text says so | hook | `typed: supervised at full, an Owner only: item is sent back (the tick decides it)` |
| At `full`, a data-loss item is let through | hook | `typed: supervised at full, a data-loss item is let through` |
| At `strict`: today's behaviour | hook | `typed: supervised at strict, BLOCKED owner: x stops as today` |
| Level unknown (no profile state): fails open to today's behaviour | hook | `typed: AGENTS_SUPERVISOR set, no profile state (level unknown): no strict check` (renamed from `...: no strict check here`) |
| Known gap closed: an unsupervised child task inherits its Parent's `Owner only:` line | hook | `typed: a child of a strict task is strict, held to its parent's line` |

Fixtures: all built inline in the test file, about 10 lines. One sup profile dir (`sup-lvl/p5/config.json`), one task copy `STR-007`, one child task `STR-008`, and two marker files. There is no separate unit test for `at sup level`: the hook tests run it end to end, and the command itself has no branches beyond refusing.

## What changed

- `/home/vi/work/repos/project_template/plugins/agents-core/lib/sup_ask.py`: new read-only `at sup level [--profile] [--task]` (`_level`).
  - It prints `level <strict|decide|full>` from `grants.level(hub, task, profile=profile)`, the same call `escalation_refused` makes.
  - It then prints `owner_only_line(hub, task)`, which follows Parent.
  - The task comes from the worker row found by session, else `--task`, else `AGENTS_SUP_TASK`.
  - It takes no lock and creates nothing. A profile with no state dir is refused with exit 2, so `st.hub` never falls back to the cwd's toplevel for an unknown profile.
  - It is registered next to `instructions`. The `owner_only_line` docstring was updated.
  - Why not `at grant show`: that command calls `effective(cwd, task)` without the profile, so it misses a level set on the profile (D5). It also does not follow Parent. This way the hook reuses the tick's own reading and needs no change to `at.py`.
- `/home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh`:
  - New `sup_scan`: calls `sup_ask.py level` with `CLAUDE_CODE_SESSION_ID=$SESSION`, `timeout 5` and the output capped. At `decide` it sets STRICT, with OWNER_ONLY being the task's line plus the data-loss line. At `full` it sets STRICT with the data-loss line only. Anything else does nothing (fail open).
  - New `scan_run` dispatcher. It replaces both `[ -z AGENTS_SUPERVISOR ] && strict_scan` sites.
  - Send-back text: at a supervisor level, the strict case says the supervisor decides this. Any send-back at that level adds "ask the supervisor with `at sup ask`, it decides at level <level>; end the turn on the `WAITING supervisor:` line it prints". At `full` it adds "only a data-loss item stops the run", and the end-turn list shows `Run: BLOCKED owner-only: data-loss: <path or command>`.
  - `unattended_owner_only` now follows the first `| Parent | <ID> |` row, up to 3 levels. It looks next to the file, then in `../_todos` and `../_todos_archived`, and uses the same ID regex as `sup.ID_RE`. This closes the phase-4 gap, so the hook and the tick read the same line.
  - The header comment was updated.
- `/home/vi/work/repos/project_template/plugins/agents-core/skills/unattended-run/SKILL.md`: 4 lines added to the "Under a supervisor" paragraph.
- `/home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh`: 9 checks as planned.

About 126 lines were added and 18 removed in total. The `state.md` diff is the orchestrator's own and was already there before this phase.

## Checks run

- `bash -n` on run-guard.sh and test-hooks.sh: ok.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: first run was 618 passed, 1 failed. My grep was lowercase and the hint started with a capital "Ask"; I changed the hint to the brief's lowercase wording. Second run: `Summary: 619 passed, 0 failed.`, rc=0.
- `python3 -m unittest scripts/tests/test_sup_ask.py`: `Ran 28 tests ... OK`.
- `python3 -m unittest scripts.tests.test_sup_land -k every_subcommand`: OK.
- Manual: `sup_ask.py level --profile nope --task ABC-1` gave rc=2 with "no profile state", and no state dir was created.

## Status: DONE_WITH_CONCERNS
## Summary: A supervised worker at `decide` or `full` is now strict: only allowed owner-only items stop it (`full`: data-loss only), and every other stop is sent back with the `at sup ask` level hint. `strict` and unknown levels behave as before. run-guard now follows Parent like the tick does.
## Concerns:
- Added a public read command, `at sup level`, in sup_ask.py rather than in at.py. It is not in sup_guard's supervisor allowlist; it is meant for workers and the hook.
- Following Parent makes an unsupervised child of a strict parent strict, where before it was not. The brief asked for this, but it does change behaviour.
## Files changed: plugins/agents-core/hooks/run-guard.sh, plugins/agents-core/lib/sup_ask.py, plugins/agents-core/skills/unattended-run/SKILL.md, plugins/agents-core/hooks/tests/test-hooks.sh
## Not checked: No test covers a slow `sup_ask.py level`. It is bounded by `timeout 5`, the same way as the `sup_event` call. The full run-all suite was not run, as instructed. No test checks that a worker row found by session takes priority over `AGENTS_SUP_TASK` in `at sup level`; that code is copied from `_run`.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-5/report.md