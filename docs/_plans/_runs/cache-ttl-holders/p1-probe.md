# P1 probe: cache TTL on a plugin card and SendMessage resume

Date: 2026-12-08. CLI: 2.1.339 (Claude Code). Account: team subscription via claude.ai login.
Credit state: not shown by `claude auth status`; inferred not on usage credits, since the 1h card
wrote to the 1h bucket (the docs say `1h` is ignored on credits).

Setup: scratch plugin `p1probe` (loaded with `--plugin-dir`), cards `probe-1h` (`experimental.cacheTtl: 1h`)
and `probe-5m` (identical, no key), model sonnet, tools Read/Bash. One scratch repo per card, 4 files, ~100KB
(~80k context after reading). Driver: `claude -p` dispatch, sleep 480, `claude -p --resume <parent>` telling the
parent to SendMessage the same agent, sleep 480, once more. Both cards ran concurrently.

Per-turn subagent usage (last three turns of the first run are the file reads; T2 and T3 are the resumes):

| Card | Turn | Time | cache read | write 1h | write 5m |
|---|---|---|---|---|---|
| 1h | 1 | 17:16:18 | 0 | 3842 | 0 |
| 1h | 2 | 17:16:19 | 3842 | 1628 | 0 |
| 1h | 3 (reads files) | 17:16:25 | 5470 | 74755 | 0 |
| 1h | resume 1 (+8 min) | 17:24:32 | 80225 | 318 | 0 |
| 1h | resume 2 (+16 min) | 17:32:37 | 80543 | 68 | 0 |
| 5m | 1 | 17:16:18 | 0 | 0 | 3842 |
| 5m | 2 | 17:16:19 | 3842 | 0 | 1628 |
| 5m | 3 (reads files) | 17:16:25 | 5470 | 0 | 74755 |
| 5m | resume 1 (+8 min) | 17:24:31 | 3448 | 0 | 77042 |
| 5m | resume 2 (+16 min) | 17:32:36 | 3448 | 0 | 77108 |

Results:
- Key honoured on a plugin card: all 1h-card writes are in `ephemeral_1h_input_tokens`; all 5m-card writes in `ephemeral_5m_input_tokens`.
- 1h resumes read 80225 of 80543 (99.6%) and 80543 of 80611 (99.9%) of context from cache; each wrote under 400.
- Control: the 5m card re-wrote ~77k of ~80k on each resume (reads only 3448, the system prefix).
- `claude --resume <parent>` worked both times; the parent resolved the same agent id and answered from memory; no "No transcript found" in any output.
- Not tested: `/clear` in the parent. A headless `-p` run cannot issue `/clear` (decision in state.md).
- Limit: gaps were 8 min only; a 1h-card gap near 60 min was not tried.

Verdict: PASS. The gate is not triggered, so P4 may set `experimental.cacheTtl: 1h`.
