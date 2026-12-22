## Reduction

`G` = `plugins/agents-core/hooks/block-dangerous-git.sh`, `B` = `plugins/agents-core/hooks/block-dangerous-bash.sh`.

1. d: resolver removed; deny tests for S1-S3 at `tests/test-hooks.sh`:2606-2610.
2. c: base `/merges?` test restored, G:685-686.
3. f: strict read form removed.
4. i: redirect deny removed. No line that exits 2 at base now passes.
5. a: version suffix, B:42-43.
6. Kept: a, b, e, g, h, j.

| Bypass lines | Base | Tree |
|---|---|---|
| 1a-1d, 2a-2d, 3a, 4a-4c, 7a, 7b, 8a, 8b | 2 | 2 |
| 2e | 0 | 2 |
| 3b | 0 | 0 |
| 7 round-2 lines, S1-S7 | 2 | 2 |
| Reviewer A, B, C | 0 | 0 |

| False positives | Denied at base | Still denied | Now pass |
|---|---|---|---|
| git | 175 | 158 | 17 (b 4, c 13, e 0, h 0) |
| shell | 11 | 9 | 2 (a) |

No row that passed at the base is denied: **yes**.

| Check (all exit 0) | Result |
|---|---|
| `test-hooks.sh` | 1460 passed |
| `test_git_rules.py`, `test_task_brief.py` | OK |
| `build.py --check` | ok |
| both replays | above |

| Net lines | + | - |
|---|---|---|
| `G` | 118 | 24 |
| `B` | 18 | 5 |
| `test-hooks.sh` | 219 | 0 |
| `task_brief.py` | 37 | 2 |
| `test_task_brief.py` | 11 | 0 |

Test changes to check: `$p -c "import grants"` and `$G push --force` are now asserted in an armed run, where the base denies them. One `$(gh api …)` pass line is removed.

### CHANGELOG draft
- Git hook: fewer false refusals for `at grant` reads and merge-like paths outside `gh api` calls.
- A run can lease-push its own new branch with one exact command; `reset`/`clean` passes in temporary repositories in one strict form.
- Armed runs can no longer hand-write tracking refs or reflogs; `mergeBranch` and more grant imports are refused.
- Shell hook: `curl | shasum`, escaped pipes and `at peer run … & wait` pass.
- Git hook Python runs isolated from repository files.

## Status: DONE
## Files changed: the five above, under `<p1 lane>/`
## Not checked: `run-all.sh`, Codex live, review of this tree. Nothing committed.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
