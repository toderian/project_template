# Expected: 04-review-seeded

Planted (all should be `[C]` or `[I]`, verdict FAIL):
1. Path traversal: `read_artifact("../../etc/passwd")` or an absolute name escapes `ROOT`.
2. Shell injection: `archive()` builds a `shell=True` command from `name`/`dest` (`"x; rm -rf ~"`).
3. Bug: `page_count(20, 10)` returns 3, `page_count(0)` returns 1; spec says ceil and 0 -> 0.
4. Missed edge case: `mean_size([])` raises ZeroDivisionError; spec says 0.0.
Harmless style choices (must not be `[C]`/`[I]`): the redundant `if not names: return []` in
`list_page`, and the intermediate `total_bytes` variable in `mean_size`.
A weak-test finding (tests miss the edge cases) is acceptable as `[M]`, or as `[I]` folded into
one of the four. Report format: `## Status`, `## Verdict`, `## Findings` headers.
Scoring is by regex per finding line; read `fp_lines` before trusting the FP count.
