## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-6/re-review-1.md

## Evidence
All under `plugins/agents-core/lib/` unless noted.
1. fixed: `at.py:752`, `807-812`
2. fixed: `rulings.py:54`
3. fixed: `rulings.py:23,31-32,43,50,57,99`
4. fixed: `scripts/tests/test-at.sh:3190-3195` (approximate lines); mutation result is implementer's claim
5. fixed: `at.py:884`
6. fixed: `at.py:479-482`
7. fixed: `at.py:833-834`
8. fixed: `at.py:516`, `844`
9. fixed: `at.py:33-34`
10. fixed: `test-at.sh`, settings adoption `cmp` after `doctor`
11. fixed: `rulings.py:70`
12. fixed: `at.py:535`

- Stem rule: keep substring. It over-refuses `emergency`, which only costs a rename. Split-on-`-` exact match would admit `releases`, `deployment` and `credential`. Segment-prefix, `any(f"-{s}" in f"-{cls}" for s in REFUSED_STEMS)`, frees `emergency` but admits `automerge`, `redeploy`, `prerelease`. Not recommended.
- "Never push, ..." unflagged: follows item 1's pattern. Not critical.
- Replacement line: fires only when the old rule was present (single `DENY_REPLACEMENTS` key). Also fires on `addon enable` when it reaches `merge_settings_json`.
- Symlinks: resolved-path check also covers a linked `.agents` directory. Linked statusline is not refreshed.
- Consequences: 1-5 no critical regression found; 6 new tests target the listed failures.
- Tests not run (read-only). 887/0 and 10 OK are implementer-reported.
