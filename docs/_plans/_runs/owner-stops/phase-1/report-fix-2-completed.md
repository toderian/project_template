## Fix round 2, completed

61 of 175 recorded git rows and 2 of 11 shell rows now pass. Round 1 passed 81 and 2. The 20 rows lost come from your "one variable command word" rule. All listed bypass lines still exit 2.

Paths are under `<p1 lane>/`. `G` is `plugins/agents-core/hooks/block-dangerous-git.sh`, `B` is `plugins/agents-core/hooks/block-dangerous-bash.sh`.

### What the tree holds

| | State | Where |
|---|---|---|
| a | All three round-1 shell-hook changes, with the `disown` and `wait $!` refusals. `B` is identical to round 1. | B:42-43, B:55, B:88 |
| b | Round-1 `at grant list` and grant-read handling | G:848 |
| c | Round-1 `/merge` path, `xargs` and variable-text rules | G:891-892, G:936-941 |
| d | Round-1 resolver plus the two fixes (see below) | G:26, G:125-163 |
| e | **Round-2 strict form kept.** It recovers the same recorded rows as round 1's rule: none. | G:1040 |
| f | Strict read-only `gh api`. Round 1's whole-command block is removed, because this form covers it. | G:896, G:938 |
| g | Dropped: base import match | |
| h | One exact lease command, plus the `update-ref` and reflog denies | G:222, G:588, G:1030 |
| i | Base splitting, plus the "word after a redirect" deny | G:724, G:755 |
| j | `python3 -I`, `mergeBranch`, `lib.at`, `at.main` | G:15 and each call |

**The two fixes in d:**
- A second variable or computed command word resolves nothing (G:127-130).
- `$'` and `$"` count only where the quote opens outside quotes (G:125).

**Two small additions in d, beyond your two:**
- A variable whose value names `printf`, `wait`, `export`, `readonly`, `command`, `builtin` or `.` resolves nothing (G:158).
- `PWD`, `OLDPWD`, `RANDOM`, `SECONDS` and `LINENO` are never resolved (G:163). Without this, round 1 passed `OLDPWD=echo; cd /tmp; $OLDPWD pr merge 1`.

Round 2's tokenizer is gone. Round 1's "explicit `-X GET` passes" case is now denied, as form f requires.

### Bypass replay (exit codes)

| findings-1.md and findings-2.md lines | Base | Tree |
|---|---|---|
| 1a, 1b, 1c, 1d | 2 | 2 |
| 2a, 2b, 2c, 2d | 2 | 2 |
| 2e | 0 | 2 |
| 3a | 2 | 2 |
| 3b | 0 | 2 |
| 4a, 4b, 4c | 2 | 2 |
| 7a, 7b, 8a, 8b | 2 | 2 |
| round 2: `$m` method, `-X $GET`, built import, `2>"/tmp/a;b"`, `>&1x`, `$p -v`, function `cd` | 2 | 2 |

### False-positive replay

| Set | Denied at base | Still denied | Now pass |
|---|---|---|---|
| git | 175 | 114 | 61 |
| shell | 11 | 9 | 2 |

No row that passed at the base is denied.

**Rows each relaxation recovers.** For b, c, d and f, I switched the one relaxation off and replayed the 61 recovered git rows.

| Relaxation | Rows that depend on it |
|---|---|
| a | 2 (shell) |
| b | 4 |
| c | 14 |
| d | 44 |
| e | 0 |
| f | 0 |

One git row needs two of them, so the git figures add to 62.

**Cost of the "one variable command word" rule:** 20 of the 114 denied rows would pass without it. If only two different variable names were refused, 18 would. Most recorded scripts call the same variable several times, for example `$U a; $U b`.

### Checks

| Command | Exit | Result |
|---|---|---|
| `bash plugins/agents-core/hooks/tests/test-hooks.sh` | 0 | 1463 passed, 0 failed |
| `python3 scripts/tests/test_git_rules.py` | 0 | OK |
| `python3 scripts/tests/test_task_brief.py` | 0 | OK |
| `python3 scripts/build.py --check` | 0 | build: ok |

### Net lines against 6b7dd61

| File | Added | Removed |
|---|---|---|
| `block-dangerous-git.sh` | 378 | 33 |
| `block-dangerous-bash.sh` | 18 | 5 |
| `test-hooks.sh` | 223 | 0 |
| `task_brief.py` | 37 | 2 |
| `test_task_brief.py` | 11 | 0 |

### Residuals
- A hand-written `Created:` line still needs this checkout's own last push before a lease passes.
- A reflog forged with another tool passes the lease check.
- Python heredocs whose prose names the grant modules stay denied.
- These older holes remain as follow-ups:
  - `git push origin --mirror>/dev/null`
  - `git push origin feat/x ";" +HEAD:main`
  - `python3 -m lib.at grant`, `import_module("lib.at")` and `runpy.run_module("lib.at")`
  - a function wrapper around `gh`
  - `hooks/lib/run-open.sh:76` and `hooks/run-guard.sh:159` without `-I`

### CHANGELOG draft
- Git hook: fewer false refusals for variables that hold a harmless program (one variable command per call), paths that merely contain "merge", and `at grant` reads.
- Git hook: a literal `gh api` read inside `$( )` and `reset`/`clean` in a temporary repository pass in a strict form.
- A run can lease-push its own new branch with one exact command; `at task run-state init` records the branch.
- New refusals: words after a redirect in `git push`, and hand writes to tracking refs or reflogs in an armed run.
- Shell hook: `curl | shasum`, escaped pipes and `at peer run … & wait` pass.
- Git hook Python runs isolated, so repository files cannot replace its modules.

## Status: DONE_WITH_CONCERNS
## Summary: Round 2 is completed as specified; bypass lines are denied and scoped checks pass.
## Concerns:
- You may want to revisit the one-variable rule, given its cost of about 20 rows. The value check at G:158 already denies `$p -v x gh`. I kept your rule.
- The restored c and d code has had no audit since the d changes.
## Blocking on: none
## Files changed:
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-bash.sh`
- `<p1 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`
- `<p1 lane>/plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py`
- `<p1 lane>/scripts/tests/test_task_brief.py`
## Not checked: `run-all.sh` (excluded by the brief); the Codex harness live; no independent review of this tree. Nothing is committed.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
