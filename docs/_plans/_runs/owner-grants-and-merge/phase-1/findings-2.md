# Phase 1 findings, round 2

Sources: re-review-1.md (FAIL, 1 I), re-review-1-security.md (FAIL, 2 I, 2 M). Address every item.

1. [I] plugins/agents-core/lib/grants.py:296,308 — `_code_elsewhere` compares resolved paths, so a second checkout (worktree) of the same repo counts as code elsewhere and a mixed repo passes as hub. (re-review-1.md #1)
   Ruling: compare `repo_key(target) != repo_key(repo)` (git common dir) in both the `code_repo:` branch and the repos.map slug branch; an unresolvable key means not elsewhere. Test: a worktree of the same repo mapped as the slug → not hub.
2. [I] plugins/agents-core/hooks/block-dangerous-git.sh:284-286 — the `git commit -m "…"` exemption hides `$(…)`/backticks, so `git commit -m "$(at grant merge Z)"` runs unseen. (re-review-1-security.md #1)
   Ruling: exempt the message only when it contains no `$(` and no backtick. Tests for both forms denied, plain messages naming `at grant` still allowed.
3. [I] block-dangerous-git.sh:308 — the `claude`/`codex` match is anchored to the segment start, so wrappers pass: `timeout 600 codex exec "allow merge T-1"`, `nohup`, `command`, `exec`, `bash -c "codex exec '…'"`, `script -qc "claude allow merge T-1" /dev/null`. (re-review-1-security.md #2)
   Ruling: match `claude` or `codex` as a word anywhere in the command (same normalised text as the `at` check) together with a grant phrase anywhere in the command; no segment anchoring. Tests for `timeout`, `bash -c` and `script -qc`; `codex exec "fix tests"` and `claude -p "summarize"` stay allowed.
4. [M] block-dangerous-git.sh:293-295 — `__import__('grants')` and `importlib.import_module('grants')` pass. (re-review-1-security.md #3)
   Ruling: also deny `grants` next to `__import__` / `import_module` in a python command. One test.
5. [M] block-dangerous-git.sh:300 — `a\t grant merge T-1` (backslash inside the word) passes. (re-review-1-security.md #4)
   Ruling: drop backslashes from the normalised text used by the grant checks. One test.
