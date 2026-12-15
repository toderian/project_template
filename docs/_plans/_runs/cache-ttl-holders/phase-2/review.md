## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] (diff) scripts/study/session_spend.py:109-112 — The card setting is inferred from the write split, so a 1h card whose writes are all 5m (cache missed, no 1h writes) is read as a 5m card. `1h set but writes are 5m` fires only on a mixed split (0 < share < 0.5). The brief's fourth verdict is only half reachable. The transcripts do not record the setting, so this is the best available signal. The implementer disclosed it. Document the limit in the docstring.
2. [M] (diff) scripts/tests/test_session_spend.py — No test for the 5 min and 60 min boundaries (GAP_MIN/GAP_MAX are inclusive). A `<` versus `<=` slip would pass.
3. [M] (diff) scripts/study/session_spend.py:110 — The move back to 5m has no 20-run floor. Rule 2 states the floor only for moving up, so this is defensible. A 1h card with 1 run and X/N < 0.5 gets `move to 5m`. State the choice in the docstring.

## Evidence
- I could not run the tests, because I only have read tools. The implementer reports exit 0 for `test_session_spend.py` and `run-all.sh`. I read the code and traced each fixture by hand.
- **N and X:** `add_file` (lines 83-101) takes gap = first ts of this turn minus last ts of the previous turn. A turn with 300 <= gap <= 3600 s adds reads + w5 + w1 to X. Every other turn adds its writes to N. That covers the first turn, gaps under 5 min and gaps over 60 min. This matches the metric. `prev` updates before the since/until `continue`, so a window edge does not fake a gap.
- **Message id dedup:** `turns()` keeps one row per id and uses the last line's usage. A streamed duplicate is therefore counted once, and the test asserts N=105 and w5=105. Content blocks are never read. The implementer says so (reply line 11), and nothing in the metric or verdict needs them. Spec miss: none, since this script computes no dispatch count.
- **Thresholds:** UP 0.75, DOWN 0.5, MIN_RUNS 20. `"review" in name` blocks `move to 1h`. The `reviewer` x20 test asserts `keep 5m`. A reviewer already on 1h (share >= 0.5) can only get `keep 1h` or `move to 5m`, never a move to 1h.
- **Cost units:** input 1, 5m 1.25, 1h 2.0, read 0.1, output 5, at line 97. The file imports only stdlib modules.
- **Test coverage:** the four brief cases (5m card with a gap, 1h card with a gap, a gap over an hour, a duplicate id) are asserted for N, X and verdict. Extra cases are mixed writes, the move rules and the main thread. All trace to the brief. No redundant tests.
- **`keep 1h` verdict:** not scope creep. A 1h card with X/N >= 0.5 needs some verdict, and the hysteresis rule (up at 0.75, down below 0.5) implies one. It is a single branch. Inferring the card from a >= 50% 1h share is sound given that the transcripts do not record the setting (see finding 1).
- **Wiring and scope:** `run-all.sh` line 50 adds exactly one STEPS line. The three scope-fence files are the only changes. The script is 170 lines against about 150 planned. The `.meta.json` sibling layout exists on disk.
- **Consequences 1-6:**
  1. n/a: the code is new, so no callers have changed.
  2. n/a: the only helper it relies on is stdlib.
  3. n/a: it is read-only, with stdout and stderr only.
  4. n/a: nothing else in this flow shares its invariant.
  5. Unreadable files or lines are skipped silently (`OSError`/`ValueError`), and a missing meta file gives `unknown`. This is acceptable for a study script.
  6. The dup fixture fails if usage were summed (N would be 115). The long-gap fixture fails if a gap over an hour went to X. The reviewer fixture fails if the review exclusion were dropped.

Report: docs/_plans/_runs/cache-ttl-holders/phase-2/review.md