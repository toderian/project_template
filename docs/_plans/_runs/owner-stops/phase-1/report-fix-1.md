## Test plan

All tests are at the hook or CLI layer. There are no new fixture files; the temporary repositories are built inside the tests.

| Behaviour | Test (in `plugins/agents-core/hooks/tests/test-hooks.sh` unless noted) |
|---|---|
| A writing `gh api` next to `$( )` is denied, and a read passes | "merge path: ..." |
| Grant-module imports are denied | "import: still denied: ..." |
| Arguments after a redirect or continuation are checked | "push: arguments behind ..." |
| A hidden variable writer is denied | "variable command: a hidden writer ..." |
| A lease push needs your own last push | "own lease: ..." |
| Scratch and `wait` neighbours are denied | the "scratch" and `at peer run` deny lists |
| The `Created:` line is written only for a new branch | `test_run_state_init_records_a_branch_it_can_call_the_runs_own_and_no_other` in `scripts/tests/test_task_brief.py` |
| Modules in the session directory do not run in the hook | "shadowed modules: ..." |

## Fix round 1

All paths are under `<p1 lane>/`. `G` is `plugins/agents-core/hooks/block-dangerous-git.sh`, `B` is `plugins/agents-core/hooks/block-dangerous-bash.sh`.

1. **Writing `gh api` with `$( )` or a backtick** (G:908): denied on a field flag, `--input`, `graphql` or a non-GET method, tested on the whole command. `mergeBranch` added (G:901).
2. **Imports** (G:786-805): the broad match applies again to code, `-c`, here-strings and piped text. The narrow statement match applies only to heredocs written by `cat` to a file. `main` and `lib.at` are covered. `tee` heredocs get the broad match.
3. **Lease push cut at `2>&1`** (G:572, G:728): redirects and continuations are removed before the split, and the lease pattern must match the whole command.
4. **Hidden writers** (G:105-175): `_` and `BASH*` are never resolved. Quotes and backslashes are removed before the checks. Non-literal `export`/`readonly` and computed command words count as writers.
5. **Lease sha** (G:553): it must be the newest `update by push` entry in the remote-tracking ref's reflog. A fetched or pulled tip, or a missing reflog, is denied. This replaces the branch-reflog check.
6. **Scratch check order** (G:1085): the pattern grep now runs first. There is no new test, because exit codes do not change.
7. **`disown` and `wait $!`** (B:88): both are refused, and compounds too. A `wait` with no argument is required.
8. **Scratch bypasses** (G:1020, G:1042): an unquoted `#` word, `git config`, `ln` or `mv` denies.
9. **`Created:` writer** (`plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py`:228, 233-262; `check` accepts the line at :482).
   - The format, written by `created_line` and read by `stack_lease_ok` (G:435-455), is the exact line `Created: <branch> <realpath of git common dir>`.
   - `run-state set --line` still refuses it (exit 2).
10. **Isolated Python** (G:13-18 and each call): all calls in the git hook use `-I`; lib scripts go through `lib_py`. `block-dangerous-bash.sh` has no Python calls.
    - The requested force-push test is denied at the base too, because that rule is grep-based.
    - I added a built-GraphQL-mutation case: with a shadowing module the base exits 0 and the tree exits 2.

### Replay of items 1 to 4

"Before" is the round 0 tree.

| Case | Base | Before | After |
|---|---|---|---|
| 1a-1d (the four `gh api` commands) | 2 | 0 | 2 |
| 2a-2d (imports) | 2 | 0 | 2 |
| 2e (`import lib.at as a`) | 0 | 0 | 2 |
| 3a (lease push) | 2 | 0 | 2 |
| 3b (plain push) | 0 | 0 | 2 |
| 4a-4c (writers) | 2 | 0 | 2 |

The commands for 7 and 8 also exit 2 now.

### Replay of recorded false positives

| Set | Denied at base | Still denied | Now pass | Round 0 passed |
|---|---|---|---|---|
| git rows | 175 | 94 | 81 | 83 |
| bash rows | 11 | 9 | 2 | 2 |

No row that passed at the base is denied now.

**Git rows still denied:**
- variable rule: 80
- dangerous reset or clean: 3
- forced add: 3
- Python import: 3
- merge fence: 2
- grant: 2
- grant store: 1

**Staying denied because of this round:** a Python program heredoc whose prose names `import` and the grant modules (min-git #12, and the Python-import rows). The hook cannot tell that prose from a real import without parsing Python, so **criterion 3 is only partly met**.

**Other recorded lines still denied:** min-git #18, #20 and #21, plus #22, whose scratch directory does not exist on this machine.

### Checks

| Command | Exit | Result |
|---|---|---|
| `bash plugins/agents-core/hooks/tests/test-hooks.sh` | 0 | 1422 passed, 0 failed |
| `python3 scripts/tests/test_git_rules.py` | 0 | 25 OK |
| `python3 scripts/tests/test_task_brief.py` | 0 | 32 OK |
| `python3 scripts/build.py --check` | 0 | build: ok |

Two coordinator/guard tests fail if `test-hooks.sh` is started from outside a git repository. From the lane checkout all pass.

### Net line change against HEAD, both rounds

| File | Added | Removed |
|---|---|---|
| `block-dangerous-git.sh` | 406 | 35 |
| `block-dangerous-bash.sh` | 18 | 5 |
| `test-hooks.sh` | 190 | 0 |
| `task_brief.py` | 37 | 2 |
| `test_task_brief.py` | 11 | 0 |

Round 0 tests that expected prose in a Python heredoc to pass were replaced by a file-heredoc pass case.

### CHANGELOG draft

- Git hook: variable commands, scratch-repository resets, grant reads and merge-path text are blocked less often; anything unresolved is still denied.
- A run can lease-push its own new branch when the last push of that branch came from this checkout; `at task run-state init` records the branch.
- Shell hook: `curl | shasum`, escaped pipes and collected background jobs pass.
- Hook Python runs isolated, so repository files can no longer replace modules inside the git hook.

## Status: DONE_WITH_CONCERNS
## Summary: All 10 fix-round items are done; scoped checks pass.
## Concerns:
- Criterion 3 is only partly met (above). Parsing the Python heredoc would recover those rows; I did not try it.
- The `Created:` writer sees only fetched refs. A remote branch not yet fetched at `init` still gets the line, though the lease still needs your own last push.
- If you merge a colleague's commits and push them yourself, a later lease rewrite of a run-owned branch can drop them.
- `plugins/agents-core/hooks/run-guard.sh`:159 runs `python3 -` without `-I`. It is outside my scope and worth the same fix.
- The follow-ups you excluded from this round remain open.
## Blocking on: none
## Files changed:
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-bash.sh`
- `<p1 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`
- `<p1 lane>/plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py`
- `<p1 lane>/scripts/tests/test_task_brief.py`
## Not checked: `run-all.sh` (excluded by the brief); the Codex harness live; no independent review of this round. Nothing is committed.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
