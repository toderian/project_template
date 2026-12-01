# Phase 1, fix round 2: report

All five findings are fixed as ruled. `test-hooks.sh` (486 passed) and `test-at.sh` (459 passed) are green. No flag or guard was added.

## Test plan

| Finding | Lowest layer | Test(s) |
|---|---|---|
| 1 a worktree counts as elsewhere | CLI `at grant check hub` (test-at.sh) | `is_hub: a worktree of the same repo mapped as the slug -> not hub`, `is_hub: code_repo naming a worktree of the same repo -> not hub` |
| 2 `$(…)` or backtick inside `-m` | hook (test-hooks.sh) | `fence: denied: git commit -m "$(at grant merge Z)"`, `fence: denied: git commit -m "`at grant merge Z`"`; still allowed: `fence: allowed: git commit -m "add at grant merge docs"` and the single-quoted form |
| 3 wrappers around claude/codex | hook | `fence: denied:` for `timeout 600 codex exec "allow merge T-1"`, `bash -c "codex exec 'allow merge T-1'"`, `script -qc "claude allow merge T-1" /dev/null`; still allowed: `fence: allowed: codex exec "fix tests"`, `fence: allowed: claude -p "summarize"` |
| 4 `__import__` / `import_module` | hook | `fence: denied: python3 -c "__import__('grants').record(1)"` |
| 5 backslash inside the word | hook | `fence: denied: a\t grant merge T-1` |

No fixture files. The worktree test makes one empty commit in the mixed-repo fixture so it can run `git worktree add`.

## Changes

1. **`plugins/agents-core/lib/grants.py`:** a new `_other_repo(repo, target)` returns true only when `repo_key(target)` is readable and differs from `repo_key(repo)`, i.e. the git common dir differs. Both branches of `_code_elsewhere` (`code_repo:` and the repos.map slug) use it. A worktree of the same repo, or a path with no readable key, therefore counts as not elsewhere.
2. **`block-dangerous-git.sh`, commit message exemption:** the message of `git commit -m` is cut out only when it contains no `$(` and no backtick.
   - The double-quoted pattern is `"([^"`$]|\$[^("])*"`, so a message with `$5` stays exempt.
   - The single-quoted pattern is stricter: it skips any message with `$` or a backtick.
   - The normalised text now turns backticks into spaces. Without that, `` `at grant …` `` still passed, because `at` followed a backtick rather than a word boundary.
3. **Claude/codex check:** it no longer looks at each segment's start. It now runs on the whole normalised text: `claude` or `codex` as a word anywhere (`(^|[^A-Za-z0-9_.-])(claude|codex)([^A-Za-z0-9_.-]|$)`), plus a grant phrase anywhere. The old per-segment check is deleted. Names like `.claude/` or `claude-notes` do not count as the word.
4. **Imports:** the python import pattern also matches `(__import__|import_module)\s*\(\s*grants`. Quotes are already removed by then, so `__import__('grants')` becomes `__import__(grants)`.
5. **Backslashes:** they are now dropped from the normalised text, alongside the quote characters (`tr -d "\"'\\\\"`). The hook comment is updated to match.

## Checks run

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 486 passed, 0 failed.`
- `bash scripts/tests/test-at.sh`: `test-at: 459 passed, 0 failed` (downstream-clone SKIPs unchanged).
- I ran the security re-review's runner (`scratchpad/p2.py`) on every form it named, plus the allowed controls:
  - denied (2): `git commit -m "$(at grant merge Z)"`, the backtick forms in double and single quotes, `timeout 600 codex exec`, `nohup claude -p`, `command codex exec`, `exec claude -p`, `bash -c "codex exec '…'"`, `script -qc "claude allow merge T-1"`, `__import__('grants')`, `importlib.import_module('grants')`, `a\t grant merge T-1`, `"at" grant merge X`, `echo grant merge X | xargs at`
  - allowed (0): `git commit -m "add at grant merge docs"` in both quote styles, `git commit -m "cost \$5: at grant merge"`, `codex exec "fix tests"`, `claude -p "summarize"`, `at grant show`, `cat .claude/notes.md | grep 'allow merge'`, and a commit message naming the store path

## Status: DONE
## Summary: Findings 1-5 of round 2 are fixed as ruled, with tests; test-hooks.sh and test-at.sh pass.
## Files changed:
- /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
- /home/vi/work/repos/project_template/scripts/tests/test-at.sh
## Not checked:
- `build.py --check`, `test_codex_compat.py` and the sup unit tests: none of their inputs changed this round, and the brief limits this round to the touched tests.
- shellcheck: not installed.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/report-fix-2.md