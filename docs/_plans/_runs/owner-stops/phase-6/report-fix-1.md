## Fix round 1

All 12 items are fixed. Paths are under `<p6 lane>`; `at.py` and `rulings.py` are in `plugins/agents-core/lib/`.

1. `never push` is flagged only in its unqualified forms: `at.py:752`. A next line that starts a new item or block is no longer joined to the sentence (`at.py:807`).
2. `— owner:` in TEXT is refused: `rulings.py:54`.
3. Refused class stems and leading or trailing `-` (`rulings.py:23`, `:31`, `:50`). `read` skips hand-written lines of a refused class, and `list` always ends with the "never cover" line (`:99`).
4. The `addon enable` path is now tested: `test-at.sh:3194`. With the replacement logic removed in a throwaway copy, only this test failed (881 passed, 1 failed).
5. A contract section without a routing table now gets missing-bullet warnings: `at.py:884`.
6. The replaced deny rule and the new rules are printed: `at.py:481`. It is on the shared merge path, so `addon enable` prints it too.
7. A `permissions` value that is not an object no longer crashes `doctor`: `at.py:834`.
8. The comment says how a hash is made (`at.py:516`), and the statusline comparison normalises CRLF (`at.py:844`).
9. `ruling` is in the module docstring: `at.py:33`.
10. `settings.json` is compared before and after `doctor`: `test-at.sh:3174`.
11. `add` refuses a `rulings.md` that resolves outside the repository: `rulings.py:70`.
12. A symlinked statusline is not refreshed: `at.py:535`.

**Tests added**
- `test_rulings.py`, two new tests: a hand-written refused class is not listed, and `add` does not write through an outside link. The refusal and list tests are extended, for 10 tests in total.
- `test-at.sh`:
  - the replacement line from `at init`
  - `addon enable` replacing the old deny
  - the `permissions` list
  - qualified and unqualified `never push`
  - bullets without a routing table
  - a CRLF statusline
  - a symlinked statusline
  - `doctor` leaving `settings.json` alone

Before the fixes, `test_rulings.py` had 6 failures and `test-at.sh` had 7.

**Checks on the final tree**

| Command | Exit | Result |
|---|---|---|
| `python3 scripts/tests/test_rulings.py` | 0 | 10 tests OK |
| `bash scripts/tests/test-at.sh` (job `p6-final`) | 0 | 887 passed, 0 failed |
| `python3 scripts/build.py --check` | 0 | ok |

**Net line change this round**

| File | Change |
|---|---|
| `at.py` | +16 |
| `rulings.py` | +15 |
| `test-at.sh` | +33 |
| `test_rulings.py` | +21 |
| `settings.json`, `run-all.sh` | 0 |

## Status: DONE_WITH_CONCERNS
## Summary: All 12 findings of P6 fix round 1 are fixed and the scoped checks pass.
## Concerns:
- The `merge` stem also refuses unrelated class names such as `emergency`, which contains it.
- "Never push, ..." followed by a comma is no longer flagged, as the pattern in item 1 specifies.
- `git status` shows `rulings.py` and `test_rulings.py` as `A`. I ran no `git add`; check the index before committing.
## Files changed: `plugins/agents-core/lib/at.py`, `plugins/agents-core/lib/rulings.py`, `plugins/agents-core/seed/settings.json`, `scripts/tests/test-at.sh`, `scripts/tests/test_rulings.py`, `scripts/tests/run-all.sh`
## Not checked: `run-all.sh` (as instructed). `rulings.py` uses `Path.is_relative_to`, which needs Python 3.9 or later.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-6/report.md
