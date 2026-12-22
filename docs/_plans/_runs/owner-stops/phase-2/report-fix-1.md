## Fix round 1

All 8 items are fixed and the scoped checks pass. Nothing is committed. `H` is `plugins/agents-core/hooks/coordinator-tools.sh`, and paths are under `<p2 lane>`.

1. **`grep -e` reading any file:** `H:95-125` sorts operands after the loop, so `-e` anywhere makes every positional a file. `--regexp` in any form is still refused. Tests from `test-hooks.sh:1517`.
2. **`test-at.sh:1352`:** the assertion now requires `:root` read, one `at-scratch-*` write entry and network off, under any random name. The `fake-peer.py` docstring is updated and it answers the probe.
3. **Fail-closed reviewer sandbox:** `lib/task_run.py:352, 504-511` probes once per harness with `task_blind._probe` and falls back to `--sandbox read-only`.
   - The profile name is random, network is off, and `ignore_cleanup_errors` is gone.
   - `lib/task_blind.py:30` gained an `env` argument, so the probe does not inherit the other harness's session variables.
   - `fake-harness.py:39` checks the filesystem entries. `test_codex_compat.py` covers both the profile and fallback paths, and `runtime-codex.md:149` is updated.
4. **`#` comments:** `H:194` refuses an unquoted word starting with `#`.
5. **Linked zones:** `H:44-83` refuses a memory or run directory that is itself a link, or a memory directory inside the repository.
6. **Task-output links:** `H:85-93` allows only this session's `subagents/` directory.
7. **Foreign run directories:** `H:70-83` honors only run directories in the session's checkout or a linked worktree.
8. **Planted modules:** the file had one Python call (`H:34`), now `python3 -I`. In a scratch copy with planted `json.py` and `hashlib.py`, `git status` exited 2 with `-I` and 0 without it. Test at `test-hooks.sh:1546`.
   - `hooks/lib/run-open.sh:76`, which this hook sources, still calls `python3` without `-I`. It is outside my fence, so it needs the same fix.

**`test-at.sh`:** before, 839 passed and 1 failed (`codex runs read-only, marked as a peer`). After, 840 passed and 0 failed.

The after-run used `GIT_CONFIG_GLOBAL=/dev/null`. An earlier run without it failed `at notify with nothing configured`, probably because this machine's global git config now sets `agents.notifycommand`.

**Old CLI:** `@openai/codex@0.147.0` ran through `npx`. With `sandbox_mode="danger-full-access"` configured, it still reported a read-only filesystem, so it honors the profile. The installed 0.178.0 passes the real probe.

| Command | Exit | Result |
|---|---|---|
| `test-hooks.sh` | 0 | 1442 passed, 0 failed |
| `test_codex_compat.py` | 0 | 13 passed |
| `test_sup_guard.py` | 0 | passed (27) |
| `test_task_run.py` | 0 | 88 passed |
| `test-at.sh` | 0 | 840 passed, with the override above |
| `build.py --check` | 0 | ok |

**Net lines this round:**

| File | Net |
|---|---|
| `coordinator-tools.sh` | +20 |
| `test-hooks.sh` | +39 |
| `task_run.py` | +23 |
| `test_codex_compat.py` | +15 |
| `fake-harness.py` | +11 |
| `fake-peer.py` | +2 |
| `test-at.sh` | +1 |
| `task_blind.py`, `runtime-codex.md` | 0 |

**Replay of recorded denials:** coordinator-tools now passes 43 of 80, down from 44. The lost one is a run directory outside the session's repository (item 7). sup-guard is unchanged at 9 of 13.

**Not checked:** no real `codex exec` or live Codex hook run, so whether Codex fires the question gate is still unverified. I did not run `run-all.sh`.

## Status: DONE_WITH_CONCERNS
## Summary: P2 fix round 1 is complete (8 items fixed, scoped checks pass, nothing committed); details are in the `## Fix round 1` section above.
## Concerns:
- `plugins/agents-core/hooks/lib/run-open.sh:76` still calls `python3` without `-I`, so a module planted in the session directory could run there. It is outside my fence.
- `test-at.sh` passed 840 of 840 only with `GIT_CONFIG_GLOBAL=/dev/null`. An earlier run without it failed one `at notify` assertion, probably because of this machine's global notify setting.
- Whether Codex fires `PreToolUse` for `request_user_input` and `request_user_input_async` is unverified.
## Files changed:
All under `<p2 lane>`:
- `plugins/agents-core/hooks/coordinator-tools.sh`
- `plugins/agents-core/hooks/hooks.codex.json` (generated)
- `plugins/agents-core/hooks/tests/test-hooks.sh`
- `plugins/agents-core/lib/sup_guard.py`
- `plugins/agents-core/lib/task_blind.py`
- `plugins/agents-core/lib/task_run.py`
- `plugins/agents-core/skills/execute-plan/references/runtime-codex.md`
- `scripts/build.py`
- `scripts/tests/fixtures/fake-harness.py`
- `scripts/tests/fixtures/fake-peer.py`
- `scripts/tests/test-at.sh`
- `scripts/tests/test_codex_compat.py`
- `scripts/tests/test_sup_guard.py`
- `scripts/tests/test_task_run.py`
## Not checked: no real `codex exec` or live Codex hook run, and `run-all.sh` was not run, so the Codex question gate and a real reviewer run remain unproven.
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-2/report.md