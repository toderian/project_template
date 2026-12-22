`G` = `plugins/agents-core/hooks/block-dangerous-git.sh`, `B` = `plugins/agents-core/hooks/block-dangerous-bash.sh`.

1. G:697: base variable-text line.
2. G:748: base `/merge`.
3. B:42-43: `-` suffix denied.
4. B:56-57: `eval` skips the rewrite.

| Bypass lines | Base | Tree |
|---|---|---|
| 1a-1d, 2a-2d, 3a, 4a-4c, 7a-8b, r2 (7), S1-S7 | 2 | 2 |
| F1a-c, F2, F3a-b, F4 | 2 | 2 |
| 2e | 0 | 2 |
| 3b, A, B, C | 0 | 0 |

| False positives | Denied at base | Still denied | Now pass |
|---|---|---|---|
| git | 175 | 171 | 4 (b 4, c 0, e 0, h 0) |
| shell | 11 | 9 | 2 (a) |

No row that passed at the base is denied: **yes**.

Exits: `test-hooks.sh` 0 (1466 passed), `test_git_rules.py` 0, `build.py --check` 0, both replays 0.

**(c) now recovers no rows.** P1 recovers 4 git rows of 175.

CHANGELOG, first bullet now:
- Git hook: fewer false refusals for `at grant` reads.

## Status: DONE
## Not checked: `run-all.sh`, Codex live, review of this tree. Nothing committed.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
