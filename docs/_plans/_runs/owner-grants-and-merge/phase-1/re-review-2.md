1: resolved. `_other_repo` compares the git common dir (`repo_key`) in both the `code_repo:` branch and the slug branch (`grants.py:297,308,312-316`). A key that can't be read counts as not elsewhere. Both worktree tests pass (test-at 459/0).
2: resolved as ruled. `-m "$(at grant merge Z)"`, the backtick forms, `-m "a \"$(…)\" b"` and the single-quoted `$(` form are all denied. Plain messages and the `$(cat <<'EOF' … EOF)` heredoc message are allowed. One adjacent defect, new finding 1 below.
3: resolved. `timeout`, `env`, `nohup`, `bash -c` and `script -qc` around claude/codex with a grant phrase are denied. Allowed: `claude -p "summarize the merge policy"`, `codex exec "explain autonomy settings"`, `ls /opt/claude-code/bin`, and `cat ~/.claude/settings.json | grep "allow merge"`.
4: resolved. `__import__('grants')`, `__import__ ('grants')` and `importlib.import_module('grants')` are denied.
5: resolved. `a\t grant merge T-1` and `a\t\ g\rant merge T-1` are denied.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 Broken Access Control (grant write fence, hub check); A03 Injection (shell parsing escapes, command substitution); LLM06/Agentic excessive agency (child session handed a grant phrase); false denials of ordinary commands
## Findings:
  1. [I] plugins/agents-core/hooks/block-dangerous-git.sh:280-282 — the `-m`/`--message` cut-out runs on the whole command whenever `git commit` appears anywhere in it, not only on the commit's own arguments.
     - Attack: `git commit --allow-empty -m wip && bash -c -m "at grant merge Z"` passes the hook (exit 0), and so does the same with `sh -c -m`.
     - Why it runs: bash and sh read `-m` as an option and run the next argument as the command string. I checked with `bash -c -m "echo EXECUTED"`, which prints EXECUTED.
     - Scope: this is plain literal text, not the variable or script-file trick the plan accepts. Agents run `git commit … && …` chains all the time.
     - Fix: cut the message only inside the segment that is the `git … commit` call, e.g. split on `;&|` first and run the sed only on segments that match `${GIT_COMMAND_PREFIX}commit`. Add a test: `git commit -m x; bash -c -m "at grant merge Z"` must be denied.
  2. [M] block-dangerous-git.sh:281 — a false denial (blocks an allowed command).
     - Trigger: `git commit -m "fix: \"quoted\" at grant merge docs"` is denied (exit 2). The pattern cuts the message off at the first `\"`.
     - Impact: low. It needs an escaped quote and grant text in the same message, and the agent can fall back to `-F`.
## Tests at risk: none. Security tests were only added (test-hooks.sh +94 lines, test-at.sh +88 lines), none deleted.
## Summary: All 5 numbered findings are fixed with no false denials of ordinary commands. One new [I] blocks: the commit-message cut-out is not limited to the commit segment, so `git commit … && bash -c -m "at grant …"` gets past the fence.

Probes are in /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/r2.txt and /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/r3.txt. Run them with p2.py from the same folder.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/re-review-2.md