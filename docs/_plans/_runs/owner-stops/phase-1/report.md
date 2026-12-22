## Status: DONE_WITH_CONCERNS

## Test plan
All tests are hook-level cases in `plugins/agents-core/hooks/tests/test-hooks.sh`. Below, G is `block-dangerous-git.sh` and B is `block-dangerous-bash.sh`, both in `<p1 lane>/plugins/agents-core/hooks/`.

| P1 criterion | Change | Tests (section, line) |
|---|---|---|
| Variable as command word | G:19 `expand_vars` writes literal values into that statement; every fence reads the result. A statement still holding `$` stays as typed. | "variable command", 2601 |
| `/merge` path segment only; read-only `gh api` in `$( )` | G:837-877; the blanket `$(` rule is gone | "merge path", 2628 |
| Grant import is a statement | G:767 | "import", 2647 |
| Grant reads piped, plus `list` | G:794 | "grant read", 2657 |
| Scratch `reset --hard` / `clean` | G:962 `scratch_only`: tree and common git dir under temp | "scratch", 2665 (includes linked worktree) |
| Lease push of own branch | G:415, G:513; other force forms name the allowed one (G:319) | "own lease", 2679 |
| `\|` in grep; `&` then `wait` | B:55, B:87 | "bash", 2722 |

## Coordinator corrections applied
- **force-own:** no new rules action; `git_rules.py` and its test are unchanged. Conditions a to e are enforced.
- **Ownership:** frontmatter `branch:` and the reflog do not prove it. A shared branch that was fetched and checked out is denied, also when named as `branch:`.
- **Variables:** no list of dangerous values; heredoc import checks are kept, with deny tests.
- **Scratch and grant reads:** both as instructed.

## Checks
- `test-hooks.sh`: 1383 passed, 0 failed. One earlier run had a `drift: a peer-check session` failure (rc 141) that did not recur.
- `python3 scripts/tests/test_git_rules.py`: 25 tests OK.
- `python3 scripts/build.py --check`: ok.
- `git diff --stat`: B 20 lines, G 369, `test-hooks.sh` 132; 489 insertions, 32 deletions.

## Replay
| Set | Denied before | Denied now | Now pass |
|---|---|---|---|
| Git JSON (221 rows) | 175 | 92 | 83 |
| Bash JSON (27 rows) | 11 | 9 | 2 |

No previously passing row is now denied. The 9 bash denials are detached peer runs.

Git rows still denied:
- **Variable rule (80):**
  - 22: a split segment starts with `$` (quoted text, newline or heredoc).
  - 19: loops, blocks or quoting.
  - 18: an argument still holds `$`.
  - 21: the value is computed, unassigned or assigned differently.
- **Forced add (3):** intended.
- **Reset/clean (3):** the directory is a variable, or the repo does not exist at replay time.
- **Merge fence (2):** one API path built from `$1` (correct). One is a remaining false positive: two `$(gh api …)` in one `for` list.
- **Grant (2):** bare `at grant` and `at grant rule --help`, neither in the criteria.
- **Other (2):** one `cat` of the rules file in the grant store; one former import hit now caught by the variable rule.

`min-git.txt`: four still deny.
- `cat` of the grant store file.
- Heredoc prose naming the owner-grant hook.
- `git add -f`.
- Scratch reset, because that directory does not exist here.

## CHANGELOG draft
- Git hook: a literal variable used as a command is resolved before the fences run; `/merge` matches only API paths.
- Git hook: `reset --hard` and `clean` pass in repositories wholly under the temp directory; grant reads can be piped.
- Git hook: a `--force-with-lease=<branch>:<sha>` push passes for a branch the run is recorded as creating.
- Bash hook: `\|` is not read as a pipe, and `&` collected by `wait` is allowed.

## Concerns
1. **The run's own branch cannot use the lease push yet.** Only `Stack:` branches pass today. The hook also reads this exact line, which nothing writes: `Created: <branch> <realpath of git common dir>`.
   - No tool creates a run's own branch, so this is not a one-line change. `task_brief.py:214` only records `branch:`.
   - Integration needs a creating step that checks no local or remote ref exists, then runs `run.append(f"Created: {branch} {common}")`, as `pr_merge.py:454-456` does for `Stack:`.
   - Like `Stack:`, the line can be written by hand.
2. A merged pull request is not detected: there is no local record, and the hook uses no network.
3. Scratch reset after `cd` requires `&&`, and `cd $S/post` stays denied.
4. Unresolved `$G push` in an unarmed session is still unchecked, as before.
5. The live hook refused one of my read-only commands as a grant-module import.

## Summary: P1 false positives reduced; the own-branch lease waits for a `Created:` writer
## Blocking on: nothing for this lane
## Files changed
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-bash.sh`
- `<p1 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`

## Not checked
`run-all.sh` (excluded by the brief); macOS bash 3.2; added hook latency.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
