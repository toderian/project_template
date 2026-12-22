## Status: NEEDS_CONTEXT

All five P2 criteria are implemented, but `scripts/tests/test_task_run.py` has 3 failures whose fix is outside my fence.

## Blocking on
The reviewer command no longer passes `--sandbox read-only`, because that flag overrides the permission profile. I need permission for these two edits, or make them yourself. On a scratch copy, the codex tests then passed (4 tests, `-k codex`).
- `<p2 lane>/scripts/tests/fixtures/fake-harness.py:59`: replace `else "-")` with `else ("read-only" if 'default_permissions="reviewer"' in argv else "-"))`.
- `<p2 lane>/scripts/tests/test_task_run.py:385`: replace `"--sandbox read-only"` with `'default_permissions="reviewer"'`.

## Test plan and changes
Paths are under `<p2 lane>`. "Hook tests" means `plugins/agents-core/hooks/tests/test-hooks.sh`.

1. **Coordinator reads and pipes**, `plugins/agents-core/hooks/coordinator-tools.sh:43-122, 158-190, 255-267`. Covers memory read/write, own run directory, task outputs, `date`, `2>&1` and filter pipes. Memory paths are resolved first; `..` and outward symlinks are denied. Tests: hook tests from :1448.
2. **Question gate**, `coordinator-tools.sh:24-38`, `scripts/build.py:78-85`. I used a `question` mode flag, so `hooks.json` is unchanged and `build.py` only appends a word. Tests: hook tests :1313 and :1435, `test_codex_compat.py`.
3. **sup-guard readers**, `plugins/agents-core/lib/sup_guard.py:104, 337-395`. Test: `OwnToolResults` in `test_sup_guard.py`.
4. **Reviewer scratch**, `plugins/agents-core/lib/task_run.py:487-500`. Test: `test_codex_compat.py`.
   - Mechanism: `-c default_permissions="reviewer"` with `permissions.reviewer.filesystem={":root"="read","<scratch>"="write"}`. `TMPDIR`, `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider` are set.
   - Verified on codex-cli 0.178.0: under `codex sandbox -P reviewer`, scratch was writable while the repository and `/tmp` were read-only. `codex debug prompt-input` showed the profile overriding a user `sandbox_mode="danger-full-access"`.
5. **Added fences**: `at pr ready` (:226) and `at lease take --serve` / `at lease resources --health` (:238-241) are refused. `at pr status --wait` and the plain lease forms stay allowed. Tests: hook tests :1420-1433.

All your corrections and both later additions are applied. Task outputs needed one fix: subagent output files are links to transcripts, which were refused.

## Checks
| Check | Exit | Result |
|---|---|---|
| `build.py`, `build.py --check` | 0, 0 | ok |
| `test-hooks.sh` | 0 | 1424 passed, 0 failed |
| `test_codex_compat.py` | 0 | 12 passed |
| `test_sup_guard.py` | 0 | 27 passed |
| `test_task_run.py` | 1 | 88 run, 3 failed (above) |

The first tests failed before the code change. The symlink, lease and `pr ready` cases were not seen failing.

`git diff --stat`: 8 files, +376 −29, all inside the fence (`hooks.codex.json` is generated).

## Recorded false positives
- **coordinator-tools:** 44 of 80 recorded denials now pass (1 already passed at base). This is an upper bound: the replay treats every run directory a call names as the session's own. The other 36 include compound commands, loops, repository reads and run-directory writes.
- **sup-guard:** 9 of 13 pass. The other 4 are `answer --owner` chat-token denials.

## CHANGELOG draft
- The coordinator may use its memory, read its run directory and task outputs, run `date`, and filter `at` output.
- Codex hooks now register the question gate (unverified on a live Codex session).
- The supervisor may `grep`, `tail` and `wc` its own tool results.
- Read-only Codex reviewers get a writable per-run scratch directory.

## Concerns
- **Codex gate unverified:** the tool names `request_user_input` and `request_user_input_async` come from session logs. Nothing shows Codex fires `PreToolUse` for them; a code comment says so.
- **Peer reviewers:** `at peer run` (`lib/peer.py`) was outside my fence and gets no scratch directory. Part of finding F15 may remain.
- **Task output links:** a link may reach any subagent transcript in the same project, not only this session's.
- **Older Codex:** a CLI without permission profiles has not been tried.

## Files changed
The 8 files are `coordinator-tools.sh`, `hooks.codex.json`, `test-hooks.sh`, `sup_guard.py`, `task_run.py`, `build.py`, `test_codex_compat.py` and `test_sup_guard.py`. Nothing is committed.

## Not checked
No real `codex exec` or live Codex hook run. I did not run `run-all.sh`.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-2/report.md
