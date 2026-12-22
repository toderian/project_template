`plugins/agents-core/hooks/block-dangerous-git.sh`:127-132. Tests in `tests/test-hooks.sh`: pass 2609; deny 2626, 2635.

| Bypass lines | Base | Tree |
|---|---|---|
| 1a-1d, 2a-2d, 3a, 4a-4c, 7a, 7b, 8a, 8b | 2 | 2 |
| 2e, 3b | 0 | 2 |
| 7 round-2 lines | 2 | 2 |

| False positives | Denied at base | Still denied | Now pass |
|---|---|---|---|
| git | 175 | 96 | 79 |
| shell | 11 | 9 | 2 |

| Check | Exit |
|---|---|
| `test-hooks.sh` (1465 passed, 0 failed) | 0 |
| `build.py --check` | 0 |
| bypass replay | 0 |
| false-positive replay | 0 |

Nothing committed. No independent review of this tree.

## Status: DONE
## Summary: Only a second variable name, or a computed command word, now blocks resolution.
## Files changed: `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`, `<p1 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`
## Not checked: `run-all.sh`, Codex live.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
