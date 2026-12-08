## Status: DONE
## Summary: Added `scripts/study/session_spend.py`, its test (3 cases) and one STEPS line in `run-all.sh`. Both brief checks pass.

## Concerns:
- **Card setting:** transcripts do not record it, so I infer it from the writes. At least 50% 1h writes means the card is on 1h. No 1h writes means 5m. Anything in between gives `1h set but writes are 5m`. That is my reading of the brief's fourth verdict; check it against what you meant.
- **Extra verdict:** I added `keep 1h`, since the brief lists no verdict for a 1h card at or above 0.5.
- **Rule choices:**
  - Agent types with "review" in the name never move to 1h.
  - The 20-run floor applies only to moving up. Moving back to 5m needs no run count.
  - `--since` defaults to 30 days ago.
- **Message ids:** usage is counted once per id, from the id's last line. I read no content blocks, so the dispatch under-count the brief mentions cannot arise.
- **Live run:** on this repo's real transcripts, `agents-core:execution-worker` gets `move to 1h` (X/N 0.77, 23 runs). That is informational only.

## Files changed:
- /home/vi/work/vitalii/repos/project_template/scripts/study/session_spend.py
- /home/vi/work/vitalii/repos/project_template/scripts/tests/test_session_spend.py
- /home/vi/work/vitalii/repos/project_template/scripts/tests/run-all.sh

## Checks:
- `python3 scripts/tests/test_session_spend.py`: exit 0. 3 tests OK, covering N, X and the verdicts for a 5m card, a 1h card, a gap over an hour, a duplicate message id, mixed writes, the move rules and the main thread.
- `bash scripts/tests/run-all.sh`: exit 0, ends with `run-all: ok`.
- `python3 scripts/study/session_spend.py --repo project-template`: ran on real data and printed per-agent rows.

## Not checked:
- **Early run-all run:** I started `run-all.sh` in the background by mistake, outside `at job run`. It finished with exit 0.
- **`at job wait`:** the `p2-wait` job that was meant to wait on it was also backgrounded and I never read its result.
- **Leftover files:** `/tmp/claude-1000/ra.log` and the `p2-wait` job log are unreviewed leftovers.