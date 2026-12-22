## Fix round 1

All 9 items are fixed, with tests. Nothing is committed. Paths are under `<p3 lane>/plugins/agents-core`.

| # | Change | Where |
|---|---|---|
| 1 | Every Python call in the three hook files uses `python3 -I`; `sup_ask.py` adds its own directory to `sys.path` | `hooks/run-guard.sh:114,164,398,430,454`, `hooks/context-guard.sh:186`, `hooks/lib/run-open.sh:89` |
| 2 | The 300-character check is back in bash. Only exit 0 accepts; 124 and 127 fail open | `hooks/run-guard.sh:425` |
| 3 | The owner-item check runs first. A push is offered only when the text uses a short allowlist of push/PR words and the current branch or remote | `hooks/run-guard.sh:449,560` |
| 4 | The given-up key is the refusal reason, the open list and every guarded state row | `hooks/run-guard.sh:619-626` |
| 5 | A small shell scanner drops only comments, quoted text with blanks and heredoc bodies. Unparseable text, or text naming an interpreter, is kept whole. The patch rule needs `tool_name: apply_patch` | `hooks/context-guard.sh:41,184-186` |
| 6 | `Awaiting merge:` and `Merged:` URLs are extracted with `match()` | `hooks/lib/run-open.sh:38-45` |
| 7 | `sup_ask.py` uses `grants.owner_acts`, so `new gate` is refused and `review cap` needs the note | `lib/sup_ask.py:478-515` |
| 8 | A review cap with the note is accepted at `decide` (owner-started and supervised) and `full` | `hooks/tests/test-hooks.sh:2016-2025` |
| 9 | A resume target with unsafe characters is left out of the command, and the message says why | `hooks/run-guard.sh:248` |

## Checks
| Command | Exit | Result |
|---|---|---|
| `bash plugins/agents-core/hooks/tests/test-hooks.sh` | 0 | 1392 passed, 0 failed |
| `bash scripts/tests/test-at.sh` | 0 | 840 passed, 0 failed |
| `python3 scripts/tests/test_run_watch.py` | 0 | 47 tests OK |
| `python3 scripts/tests/test_sup_ask.py` | 0 | 36 tests OK |
| `python3 scripts/build.py --check` | 0 | clean |

The new tests failed before the fix. `test-at.sh` and the Python suites ran before the last two context-guard edits (`$'…'` and `''#`); `test-hooks.sh` ran after them.

## Expectations changed this round
- A matcher that cannot load: accepted before, now sent back (item 2).
- An `at grant show` timeout: accepted before, now sent back, because every armed run is strict without the level.
- The strict-context `state.md` patch case now sends `tool_name: apply_patch` (item 5).
- The "open a pull request" push case no longer uses `owner-only: external:`, which is now accepted as an owner item (item 3).
- `test_sup_ask.py`: `review cap` and `new gate` left the always-escalated list (item 7).

## Net lines per file
These are against base `6b7dd61`, both rounds together; I did not snapshot the tree between rounds.

| File | Net |
|---|---|
| `hooks/context-guard.sh` | +101 |
| `hooks/lib/run-open.sh` | +13 |
| `hooks/run-guard.sh` | +127 |
| `hooks/tests/test-hooks.sh` | +182 |
| `lib/grants.py` | +26 |
| `lib/sup_ask.py` | +16 |
| `lib/at.py`, `lib/run_watch.py` | 0 |
| `scripts/tests/test-at.sh` | +2 |
| `scripts/tests/test_sup_ask.py` | +12 |

## Remaining limits
- **Push offer:** it is deliberately narrow. Wording such as "push the branch so CI runs" gets the ordinary strict send-back instead.
- **Strict context, false refusals:** a command that also runs `python3` or `bash` is scanned whole, so a handoff note in it that names the next phase command is refused.
- **Strict context, gaps:** a script written to a file and run later is not detected, nor is code passed to `perl` or `node`.

The first report's concerns 2 (supervisor looser than the guard) and 7 (`bash -c` passing strict mode) are now fixed.

## Status: DONE
## Summary: all 9 review and security findings are fixed and the scoped checks exit 0.
## Concerns: the three limits above.
## Files changed: `hooks/context-guard.sh`, `hooks/lib/run-open.sh`, `hooks/run-guard.sh`, `hooks/tests/test-hooks.sh`, `lib/at.py`, `lib/grants.py`, `lib/run_watch.py`, `lib/sup_ask.py`, `scripts/tests/test-at.sh`, `scripts/tests/test_sup_ask.py`
## Not checked: `run-all.sh`; a live Claude or Codex session.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-3/report.md
