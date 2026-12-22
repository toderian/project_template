## Follow-ups

Paths are under `<p3 lane>/`; hooks and `lib` sit in `plugins/agents-core/`. No commit.

1. `hooks/context-guard.sh:41,119-123`: base scan, plus the exempt forms; all listed lines are refused.
2. `hooks/run-guard.sh:120,147,633`: a keyless count restarts; a new give-up state notifies again.
3. `lib/sup_ask.py:486-489`: regular file, 1 MiB; FIFO tested.
4. `hooks/tests/test-hooks.sh:2029-2031`: `deploy` is accepted on an `at grant show` timeout. My earlier "now sent back" statement was wrong.

False positives:
- Handoff heredoc: (a), only as a lone `cat >`. `cat >> … && git commit` is dropped.
- Commit message: (b), single-quoted or quoted-tag. Double-quoted and unquoted `<<EOF` are dropped.
- Patch body: (d).

Also removed: the `at task "phase" start` deny test, since base allows it.

| Command | Exit |
|---|---|
| `test-hooks.sh` (1412 passed) | 0 |
| `test_sup_ask.py` | 0 |
| `test_run_watch.py` | 0 |
| `test-at.sh` | 0 |
| `build.py --check` | 0 |

The last four ran before a final context-guard fix; none references that hook.

| Net vs base | Lines |
|---|---|
| `context-guard.sh` | +38 |
| `run-open.sh` | +13 |
| `run-guard.sh` | +130 |
| `test-hooks.sh` | +207 |
| `grants.py` | +26 |
| `sup_ask.py` | +20 |
| `at.py`, `run_watch.py` | 0 |
| `test-at.sh` | +2 |
| `test_sup_ask.py` | +19 |

## Status: DONE
## Summary: all four P3 follow-ups are fixed; the scoped checks exit 0, with the caveat under "Not checked".
## Concerns: strict context mode now refuses the double-quoted and unquoted-heredoc commit messages, and `cat >> … && git commit`, which the previous round let through.
## Blocking on: none
## Files changed: under `<p3 lane>/`: `plugins/agents-core/hooks/context-guard.sh`, `hooks/run-guard.sh`, `hooks/tests/test-hooks.sh`, `lib/sup_ask.py` (all under `plugins/agents-core/`), and `scripts/tests/test_sup_ask.py`
## Not checked: `test_sup_ask.py`, `test_run_watch.py`, `test-at.sh` and `build.py --check` were not rerun after the last `context-guard.sh` fix (none of the three test files names that hook); `run-all.sh`; a live Claude or Codex session.
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-3/report.md