# Phase 6 findings, round 1

Source: review.md (PASS with 3 important findings).

## Fix
1. I1: the supervised queue key covers the task or session as well as the message hash, so two workers that get the same prompt each queue a notice.
2. I2: a supervised worker's permission prompt also reaches the owner. Only the owner can answer a permission prompt; the tick cannot.
   - After writing the queue entry, send `at notify` the way watcher notices do (sup_watch `_notices`). Use the same once-only key.
   - If the queue write fails (no profile dir, no row), fall back to `notify_owner PROMPT`.
   - Test both paths.
3. I3: the once-only key gets a time bucket of 10 minutes (`prompt-<cksum>-<epoch/600>`, task or session included as in item 1). The generic "needs your permission to use Bash" message then notifies again on a later prompt, but not on a burst. Test: the same payload in the same bucket sends nothing; a later bucket sends again. Make the bucket injectable in tests through an env var, for example `AGENTS_PROMPT_BUCKET`.
4. M1: restore the space in the `# marker_targets:` comment.
