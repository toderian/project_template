## Test plan

All hook tests are in `plugins/agents-core/hooks/tests/test-hooks.sh`. There are no new fixture files.

| Behaviour | Tests |
|---|---|
| Only a literal `gh api` read passes next to `$( )` | "merge path: ..." |
| Grant imports keep the whole-text match | "grants: still denied: ..." |
| Only one lease-push form passes, and it runs for two rounds | "own lease: ..." |
| A push with words after a redirect is denied | "push: ..." |
| Variables resolve only in the strict form | "variable command: ..." |
| A tracking ref or reflog cannot be written by hand | "trust inputs: an armed run cannot forge ..." |
| Only one scratch form passes | "scratch: ..." |
| Shell hook deny cases | "bash: still denied: ..." |

## Fix round 2

**This round gives back most of P1.** Of the recorded false positives, 4 of 175 git rows and 0 of 11 shell rows now pass. Round 1 passed 81 and 2.

I rebuilt the git hook from 6b7dd61 and added only whole-form allow-lists and extra denies. `block-dangerous-bash.sh` is now identical to the base. `G` below is `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`.

### Relaxations

1. **Read-only `gh api` next to `$(`** (G:787-800, applied at G:826). Every call must match this, with `WORD` = `[A-Za-z0-9_./:=,@%+][A-Za-z0-9_./:=,@%+-]*`:
   ```
   (^|after $( ` ; & | newline) gh api (ARG)+ [2>&1|2>/dev/null] then ) ` ; newline && || | or end
   ARG = (--jq|-q|--template|-t) ('[^'$]*'|WORD) | --paginate|--slurp|--include|-i|--silent | (--hostname|--cache) WORD | WORD other than graphql
   ```
   The command must also have no backslash, `()`, `alias` or `function`, and no other `api` word. `-X GET` is now denied.
2. **Imports in a heredoc written to a file: dropped.** The base match applies to the whole text. It recovered no recorded row.
3. **Lease push** (G:117), matched on the whole trimmed command, with the same branch twice:
   ```
   ^git push ([A-Za-z0-9._/-]+) --force-with-lease=([A-Za-z0-9._/-]+):([0-9a-f]{40}) ([A-Za-z0-9._/-]+)( 2>&1)?( \| (tail -[0-9]+|cat))?$
   ```
4. **Plain push splitting** is back to the base. A new deny (G:619-650) refuses any `git push` with a word after a redirect target. A failed parse also refuses.
5. **Variable commands** (G:27-108). The whole command must tokenize as words, `'…'`, `"…"` without `\` or a substitution, redirects, and `;`, newline, `&&`, `||`, `|`.
   - Assignments come first, as `name=<literal>`, each name once. Literal `cd` may sit among them.
   - Other command words are literal. The only builtins allowed are `echo`, `cd`, `pwd`, `true`, `false`.
   - A variable command word has no other `$` in its statement.
6. **Lease sha** (G:466) is unchanged. In an armed run, `update-ref` on `refs/remotes/` (or `--stdin`) and `>`, `tee`, `cp`, `mv` into reflogs are now denied (G:915).
7. **Scratch repositories** (G:925):
   ```
   ^(cd P && )?git( -C P)? (reset( (-q|--quiet|--hard|REF))+|clean( (-[fdxXqn]+|--force))+)( && git (apply|status|log|diff)( W)*)*$
   ```
   `P` is a literal absolute path without `..`. The tree and the common git dir must be under the temp directory.

**Also dropped to the base:**
- `at grant list` and the grant-read redirect handling.
- The narrower `/merge`, `xargs` and variable-text merge rules.
- All three shell-hook changes: `curl … | shasum`, `\|`, and `at peer run … & wait`.

### Bypass replay (exit codes)

| Lines | Base | Tree |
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
| git | 175 | 171 | 4 |
| shell | 11 | 11 | 0 |

No row that passed at the base is denied.

**Given back this round:**
- 77 git rows and 2 shell rows that round 1 passed.
- In `min-git.txt`: entries 3, 4, 5 (merge word in a path) and 15, 17 (grant reads).
- Entries 12, 18, 20, 21 and 22 were already denied.

The recorded rows are mostly long scripts with heredocs and several statements, so strict whole-command forms rarely match them.

### Where splitting or stripping differs from the base

No base line that splits or strips a command is changed. These additions read the command their own way:

| Where | What it does | Why |
|---|---|---|
| `expand_vars` | rewrites variable command words, only in form 5 | the rules then read the program that runs |
| `TRIMMED` | trims outer whitespace, only to match forms 3 and 7 | anchored match |
| `api_reads_only` | removes matched calls in its own copy | decides only whether to relax |
| `words_after_redirect` | tokenizes its own copy | can only deny |

### Extra denies beyond the base
`mergeBranch`, `lib.at` imports, `at.main`, the redirect rule and the reflog rule. The redirect rule also refuses a comment after a redirect on a push line.

### Residuals
- An agent can write a `Created:` line into `state.md` by hand. The lease still needs this checkout's own last push.
- A reflog forged with another tool passes the lease check.
- Python heredocs whose prose names the grant modules stay denied, so plan criterion 3 is narrowed.
- These pre-existing holes are follow-ups:
  - `git push origin --mirror>/dev/null`
  - `python3 -m lib.at grant …`, `import_module("lib.at")` and `runpy.run_module("lib.at")`
  - a function wrapper around `gh`
  - `hooks/lib/run-open.sh:76` without `-I`
- Also pre-existing, found now: `git push origin feat/x ";" +HEAD:main` exits 0 at the base and in the tree.
- `hooks/run-guard.sh:159` runs `python3 -` without `-I`.

### Checks

| Command | Exit | Result |
|---|---|---|
| `bash plugins/agents-core/hooks/tests/test-hooks.sh` | 0 | 1437 passed, 0 failed |
| `python3 scripts/tests/test_git_rules.py` | 0 | OK |
| `python3 scripts/tests/test_task_brief.py` | 0 | OK |
| `python3 scripts/build.py --check` | 0 | build: ok |

### Net line change against HEAD

| File | Added | Removed |
|---|---|---|
| `block-dangerous-git.sh` | 256 | 26 |
| `block-dangerous-bash.sh` | 0 | 0 |
| `test-hooks.sh` | 186 | 0 |
| `task_brief.py` | 37 | 2 |
| `test_task_brief.py` | 11 | 0 |

Tests for the dropped relaxations are removed or now expect a deny.

### CHANGELOG draft
- Git hook: a few literal forms are no longer blocked: a `gh api` read inside `$( )`, a variable holding a harmless program, and `reset`/`clean` in a temporary repository.
- A run can lease-push its own new branch with one exact command; `at task run-state init` records the branch.
- New refusals: words after a redirect in `git push`, and hand writes to tracking refs or reflogs in an armed run.
- Git hook Python runs isolated, so repository files cannot replace its modules.

## Status: DONE_WITH_CONCERNS
## Summary: The strict-form rule is applied; all listed bypasses are denied and the scoped checks pass.
## Concerns:
- P1's goal is largely unmet: 4 of 175 git rows and 0 of 11 shell rows are recovered. The owner should decide whether P1 is still worth shipping, or re-plan it around a real shell parser.
- Forms 1, 5 and 7 are still hand-written matchers over shell text. They have had no independent review in this form.
## Blocking on: none
## Files changed:
- `<p1 lane>/plugins/agents-core/hooks/block-dangerous-git.sh`
- `<p1 lane>/plugins/agents-core/hooks/tests/test-hooks.sh`
- `<p1 lane>/plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py`
- `<p1 lane>/scripts/tests/test_task_brief.py`
## Not checked: `run-all.sh` (excluded by the brief); the Codex harness live; no independent review of this round. Nothing is committed.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-1/report.md
