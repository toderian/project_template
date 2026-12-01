## Fix round 1

1. **I1: done.** The once-only key now hashes the session and the message: `cksum "<session> <message>"`. Each worker has its own session, so two workers with the same prompt each get their own queue entry and their own key. I used the session, not the task, because the worker's task is only known inside the python queue writer. Tests: `prompt: another worker with the same prompt queues its own notice` and `prompt: the key is prompt-<cksum of session and message>-<bucket>`.
2. **I2: done.**
   - The supervised path runs as one detached subshell. The python writer adds the queue entry (or finds the open one with the same key) and prints its id. Then it calls `notify_owner PROMPT "supervisor <profile> queued <Qn>: <msg>" <key>`, which runs `at notify --event prompt-<key>`, so the once-only key is the same one.
   - If the queue write fails (no profile dir or no registry row, both now exit 1), it falls back to a plain `notify_owner PROMPT "<msg>" <key>`.
   - `notify_owner` takes an optional third argument, the event key.
   - The notice goes through `notify_owner`, not `_run_at(["notify", title])` as in sup_watch's `_notices`. That keeps the guard's `.sent` once-only key and the title cap, and the message stays in the body.
   - Tests: `prompt: a supervised worker's prompt reaches the owner, naming the queue entry`, `prompt: the same supervised prompt in the same bucket queues and sends nothing`, `prompt: a supervised worker with no registry row notifies the owner directly`.
3. **I3: done.** The key is `<cksum>-<bucket>`, and the event becomes `prompt-<cksum>-<bucket>`. The bucket is `$(date +%s)/600`, or `AGENTS_PROMPT_BUCKET` when set, with digits only and at most 12. The test helper sets bucket 100 by default. Tests: `prompt: the same prompt in the same bucket sends nothing` and `prompt: the same prompt in a later bucket sends again` (bucket 101).
4. **M1: done.** Restored the space: `# marker_targets: "<kind>...`.

## Checks
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 637 passed, 0 failed.` (rc=0). All 16 `prompt:` checks pass.
- `python3 scripts/build.py --check`: `build: ok` (rc=0).
- `jq '.hooks|has("Notification")' plugins/agents-core/hooks/hooks.codex.json`: `false`.

## Status: DONE_WITH_CONCERNS
## Summary: Applied all 4 fix items. The key is per session and per 10-minute bucket (`AGENTS_PROMPT_BUCKET` overrides the bucket). A supervised prompt now also notifies the owner and falls back to a plain notice when the queue write fails. The comment space is back. Tests are green.
## Concerns: I2's owner notice goes through `notify_owner` (the guard's `.sent` key, title "Run PROMPT: <ids> supervisor p1 queued Qn: <msg>"), not sup_watch's `_run_at` title form. The I1 key is scoped by session, not by task.
## Blocking on: none
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh (hooks.json unchanged this round)
## Not checked: I did not run the full run-all suite or a live harness, so the real Notification payload field names are still unverified.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-6/report-fix-1.md