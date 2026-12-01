## Status: DONE
## Verdict: PASS
## Findings: 1 (C:0 I:0 M:1)
1. [M] `plugins/agents-core/hooks/run-guard.sh:152` — the queue-write failure path is not separated from a python timeout or crash. Any non-zero exit from the writer sends the plain fallback notice. This is acceptable: the owner still hears about the prompt, and the once-only key stops a repeat. Note only.

## Evidence
- **Item 1 (I1), fixed.**
  - `run-guard.sh:178` builds the key as `cksum "${SESSION} ${PROMPT_TEXT}"`, so the session is part of it. Two workers with the same prompt get different keys.
  - The queue dedupe at lines 150-151 matches on `notice == "prompt"` and the same key.
  - Tests: "another worker with the same prompt queues its own notice" and "key is prompt-<cksum>-<bucket>".
  - The report says session, not task. That fits the binding Decision: it names "task/session".
- **Item 2 (I2), fixed.**
  - On a successful queue write, line 156 sends `notify_owner PROMPT "supervisor … queued ${qid}: …" "$2"`.
  - The writer exits 1 for no profile dir (lines 142-143) or no registry row (lines 146-147), and then `|| notify_owner PROMPT "$1" "$2"` runs. The fallback fires only on that failed write.
  - The same key is used on both paths.
  - Deviation, accepted: it goes through `notify_owner` and not `_run_at(["notify", title])` as sup_watch's `_notices` does. That keeps the guard's `.sent` once-only key and the 200-character title cap. I judge this reasonable.
  - Tests cover both paths: the owner notice naming the queue entry, and the no-registry-row fallback.
- **Item 3 (I3), fixed.**
  - Line 177: bucket is `AGENTS_PROMPT_BUCKET` or `$(date +%s)/600`, digits only, at most 12 characters, `:-0` default.
  - Key is `<cksum>-<bucket>`, and the event is `prompt-<key>`. The key is digits and a dash, so it is safe in the event name.
  - Tests cover the same bucket sending nothing and a later bucket (101) sending again.
- **Item 4 (M1), fixed.** The space in `# marker_targets: "<kind>…` is restored (diff context).
- **No regressions.**
  - The notification block always ends in `echo '{}'; exit 0` (lines 181-186). `jq` calls are guarded with `2>/dev/null`.
  - `sup_prompt` runs in a detached subshell with `</dev/null >/dev/null 2>&1 &`. Python is bounded by `timeout 10` when `timeout` exists, plus the 4 s lock wait.
  - `notify_owner` is unchanged apart from the optional key. It is still detached, the title is cut to 200, and the body is ASCII-sanitised from text capped at 300 characters.
  - The hook is armed-only: the marker gate at lines 55-58 returns `{}` first.
  - `hooks.json` has the `permission_prompt` matcher. Per the report, `hooks.codex.json` has no Notification entry, and I did not re-check that.
- **Tests.** I ran `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 637 passed, 0 failed.`

Consequences:
1. `notify_owner` signature gained an optional `$3`. Every old caller passes two arguments and takes the cksum default, so there is no change.
2. `notify_owner` now accepts `PROMPT`. The `SUP_HANDLED` early return does not trigger on this path, because `sup_signal` is never called.
3. New path: the notification entry writes a queue entry (source watcher, non-blocking, text capped at 200) and an `at notify`. It does nothing else.
4. Other flows are unaffected: the Stop path never reaches the notification block.
5. Failure paths are silent, with everything redirected to `/dev/null`. No raw text goes into the event key.
6. Failing inputs:
   - A same-session, same-text, same-bucket repeat fails if the dedupe breaks.
   - A different-session repeat fails if the key loses the session.
   - A later bucket fails if the bucket is dropped.
   - A missing registry row fails if the fallback does not fire.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-6/re-review-1.md