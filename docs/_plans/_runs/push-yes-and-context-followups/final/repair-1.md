Status: DONE
- **Signal:** `hooks.codex.json` is generated, and `build.py` already adds the word `codex` to the Codex `run-guard.sh` Stop command. I did the same for `context-guard.sh`: `scripts/build.py` appends ` codex` to its Pre and Post commands in the Codex manifest only. The hook sets `AGENTS_CODEX=1` when `$2` is `codex`, and `at.py` skips the 110k default when that variable is set. A Codex session, armed or not, now follows the pre-P4 rule (`autoCompactWindow` turns the budget off). The signal is reliable because it comes from the generated manifest and uses no transcript sniffing or new option.
- **Doc:** the "(Codex included)" clause in `context-budget.md` is replaced by "on Claude Code". The `at.py` docstring now says "Claude --coordinator marker".
- **Numstat (excluding run files):**

  | File | Added | Removed |
  |---|---|---|
  | `context-guard.sh` | 1 | 0 |
  | `build.py` | 4 | 0 |
  | `at.py` | 2 | 2 |
  | `context-budget.md` | 1 | 1 |
  | `test-hooks.sh` | 4 | 0 |
  | `hooks.codex.json` (generated) | 4 | 4 |

- **Test:** "an armed Codex coordinator keeps the pre-P4 rule (window set: no budget)" runs the hook with the `codex` argument, a coordinator marker and a 120k transcript, and expects rc=0.
- **Checks:** `build.py` and `run-all.sh` both pass (`run-all: ok`). `test-at` ran 855 passed, 0 failed, and `test-release` ran 39 passed, 0 failed.
- **Not checked:** a real Codex session passing the `codex` argument. The `at.py` line is long. The Codex `Agent` matcher is left as is, as asked.
- **Side effect:** `docs/_plans/_runs/push-yes-and-context-followups/state.md` shows +1 line in `git diff`, which is not my edit.

Report: docs/_plans/_runs/push-yes-and-context-followups/final/repair-1.md