## Test plan

| Check (Phase 6) | Lowest layer | Test name(s) in `plugins/agents-core/hooks/tests/test-hooks.sh` |
|---|---|---|
| Armed run with a prompt payload sends one notification | hook script, stub notify cmd | `prompt: an armed run exits 0 and prints only {}`, `prompt: an armed run notifies the owner with the message` |
| The same payload again sends nothing (key is a hash of the message) | hook script | `prompt: the same prompt again sends nothing` |
| Not armed: nothing sent | hook script | `prompt: a session that is not armed exits 0`, `prompt: a session that is not armed sends nothing` |
| Only `permission_prompt` counts (the script checks this too, not just the matcher) | hook script | `prompt: another notification type sends nothing` |
| Supervised worker: one queue notice, kind `prompt`, no direct notify | hook script + real `sup_state` in a temp profile | `prompt: a supervised worker exits 0`, `... queues one watcher notice of kind prompt`, `the same supervised prompt again queues nothing`, `... does not notify the owner directly` |
| No `jq`: fails open | hook script, PATH emptied | `prompt: no jq exits 0 and prints only {}`, `prompt: no jq sends nothing` |
| Codex file has no Notification hook | build check | `python3 scripts/build.py --check` plus a `jq` probe |

No new fixtures. The tests reuse `note_setup`, `NOTE_CMD`, `note_count` and a temp sup profile (2 lines of python).

## What changed

- **`plugins/agents-core/hooks/run-guard.sh`** (+50 lines):
  - `notify_owner` now accepts kind `PROMPT`.
  - New `notification` entry point. It runs after the existing guards: guard dir, `jq` (fails open), session marker, and DONE (inactive marker). It handles only `notification_type == permission_prompt`.
  - It reads the message with `jq -j`, turns newlines into spaces, and passes it through `ascii` (printable ASCII only), capped at 300 characters. `notify_owner` already caps the title at 200 characters.
  - Unsupervised: it calls `notify_owner PROMPT "<msg>"`. That sends a detached `at notify` with event `prompt-<cksum of "PROMPT msg">`, so a repeat is sent once.
  - Supervised (`AGENTS_SUPERVISOR` set): new `sup_prompt` runs a detached python3 call. The call is bounded by `timeout 10`, and the lock wait inside python is 4 s. It finds the worker's registry row by session (falling back to `AGENTS_SUP_TASK`). It then adds a queue entry: source `watcher`, `blocking: false`, `notice: "prompt"`, `key: <cksum>`, question `prompt <TASK>: <msg>`. It skips this while an open entry already carries the same key.
  - Always prints `{}` and exits 0.
  - Header comment updated.
- **`plugins/agents-core/hooks/hooks.json`**: added a `Notification` hook, matcher `permission_prompt`, command `run-guard.sh notification`. `build.py` regenerated; `hooks.codex.json` is unchanged and still has no Notification hook, because `CODEX_HOOK_EVENTS` leaves it out.
- **`plugins/agents-core/hooks/tests/test-hooks.sh`** (+42 lines): the 12 checks above. They use their own guard dir, because the earlier `AGENTS_RUN_GUARD_DIR` is unset before this point.
- **Why an entry point in run-guard.sh and not a new script:** it reuses `notify_owner`, `ascii`, the marker lookup and the DONE check as they are. That is what the plan names.

## Checks run

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 633 passed, 0 failed.` (rc=0). The first run failed one check: the message picked up a trailing space from the newline `jq -r` prints. Switching to `jq -j` fixed it.
- `python3 scripts/build.py` then `python3 scripts/build.py --check`: `build: ok` (rc=0).
- `jq '.hooks|has("Notification")' plugins/agents-core/hooks/hooks.codex.json`: `false`.
- Codex hook counts did not change, so `test-codex-live.sh` and `test_codex_compat.py` were not edited and not run.

## For the reviewer

- **"Kind prompt" interpretation:** there is no `prompt` event kind in `sup_state.EVENT_KINDS`, and adding one would mean editing `lib/` (sup_state, sup_watch NOTIFY), which is outside the scope fence. So the notice is a watcher-style entry in the queue (shown by `at sup queue`) with `notice="prompt"`, written straight through `sup_state`. It is not a `sup_event.py` event. The watcher does not send an extra `at notify` for it, and `_stale` does not close it automatically: the entry stays until someone answers it.
- **Armed only:** the supervised branch, like the other one, fires only for an armed, not-DONE marker. A supervised worker that never armed the guard queues nothing.
- **No hook `timeout` field:** I left it out of hooks.json to match the other entries. The script returns at once because both paths are detached.

## Status: DONE_WITH_CONCERNS
## Summary: An armed run's permission prompt now notifies the owner (kind PROMPT, once per message hash). A supervised worker queues a non-blocking watcher notice of kind `prompt` instead. The hook always exits 0 and fails open without jq. The Codex hook file has no Notification hook.
## Concerns: The supervised notice is a queue entry (`source=watcher`, `notice=prompt`), not a new `sup_event` kind: adding the kind needs `lib/` edits outside the fence. Both paths require an armed marker.
## Blocking on: none
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/hooks.json, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh (hooks.codex.json regenerated with no change)
## Not checked: I did not run the full run-all suite or the live Claude/Codex tests. Whether the real harness payload carries `notification_type` and `message` with these names is assumed from the hook docs, not tested live.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-6/report.md