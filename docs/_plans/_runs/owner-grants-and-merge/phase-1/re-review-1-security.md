Two of the four findings are fixed; two are still open, so the verdict is FAIL.

3: open — the new `git commit -m` exemption lets a command substitution inside the message run unseen: `git commit -m "$(at grant merge Z)"` exits 0. All four listed forms are now denied.
4: resolved — the import and `grants.py`-as-script forms are denied, `wc grants.py` is allowed, and the hook comment names the same-uid limit. `__import__`/`importlib` variants still pass (M).
5: open — 5a matches the CLI text, but 5b checks only the start of the segment, so `timeout 600 codex exec "allow merge T-1"` passes. `codex exec` has no 5a backstop.
6: resolved — no `agents.hubRepo` is left in `lib/` or `hooks/`. `at grant hub|unhub` is denied in agent Bash, Write to the store is denied, and a test asserts the git-config marker no longer counts.

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 Broken Access Control (grant fence bypass, child-session forgery, hub marker), A04 Insecure Design (commit-message exemption), LLM06 Excessive Agency (self-grant). I also checked that ordinary commands are not falsely denied.
## Findings:
1. [I] plugins/agents-core/hooks/block-dangerous-git.sh:284-286 — The `-m "…"` exemption removes the whole double-quoted message before matching. But `$(…)` and backticks inside double quotes still run. So `git commit -m "$(at grant merge Z)"` and `git commit -m "x $(at grant merge Z)"` both exit 0. That is a new path around finding 3. Fix: keep the exemption only when the message has no `$(` and no backtick, or exempt single-quoted messages only.
2. [I] plugins/agents-core/hooks/block-dangerous-git.sh:308 — The `claude`/`codex` match is tied to the start of the segment (`^[[:space:](]*(env …)?`). Any wrapper therefore passes: `timeout 600 codex exec "allow merge T-1"`, `nohup …`, `command …`, `exec …`, `bash -c "codex exec '…'"` (the same form finding 3 asked to catch) and `script -qc "claude allow merge T-1" /dev/null`. Codex runs owner-grant.sh (hooks.codex.json:88) and has no headless marker, so a wrapped `codex exec` can forge a grant. `script` gives `claude` a TTY, so the entrypoint is `cli` and 5a does not apply. Fix: match `(claude|codex)` as a word anywhere in the segment, as the `at` check does. Add tests for `timeout` and `bash -c`.
3. [M] block-dangerous-git.sh:293-295 — `python3 -c "__import__('grants').record()"` and `importlib.import_module('grants')` pass. This is accepted under the same-uid limit. A cheap extra rule is to also deny the token `grants` next to `__import__`/`import_module`.
4. [M] block-dangerous-git.sh:300 — `a\t grant merge T-1` (a backslash inside the word) still passes. It was in my earlier finding 1, but the ruling did not list it.
## Tests at risk: none deleted or weakened. test-hooks.sh: 475 passed, 0 failed (I ran it again).
## Summary: No false denials: all 19 ordinary commands I tried pass, including commit messages that name `at grant`, `import grants` or `allow merge`, `wc grants.py`, plain `claude`, `claude -p "summarize"`, `codex exec "fix tests"`, and `at grant show|check`. Findings 4 and 6 are resolved. Finding 3 is open because the commit-message exemption runs `$(…)` unseen. Finding 5 is open because a wrapped `codex exec` or `claude` still slips past the fence.

**How I checked:**
- I sent payloads straight to the hook from a scratch runner: `/tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/p2.py`.
- For 5a, `claude.exe` contains `s.set("CLAUDE_CODE_ENTRYPOINT",e?"sdk-cli":"cli")`. I did not confirm that `e` means non-interactive, or that hook processes inherit the value.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/re-review-1-security.md