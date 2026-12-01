1: resolved. `git commit -m x; bash -c -m "at grant merge Z"` and the `&&`, `||`, `|`, `&`, newline and `bash -c -m "…" git commit` forms are all denied (exit 2). The fix adds no new bypass.

## Status: DONE
## Verdict: PASS
## Categories checked: A03 Injection (the shell-parsing fence around `at grant`, the grant store, python grants.py and claude/codex grant phrases), A01 Access Control (who can write a grant)
## Findings:
  - None against item 1. I ran 20 probes through `scratchpad/p2.py` (`rv3/q.txt`). Denied: all separator forms, `$(…)` outside and inside the message, `-- "$(…)"`, `--message=… && claude -p "allow merge"`, `env git commit -m "at grant…"`, `(git commit -m "at grant…")`.
  - Allowed, so no false denials: single-line `-m "add at grant merge docs"` in both quote styles, `git -C /tmp/r commit -m …`, a message naming the store path, and a heredoc `git commit -F - <<'EOF'` naming at grant.
  - `git commit -m "a; at grant merge Z"` is denied. That is the fail-closed case the ruling accepted.
## Remaining risks (both existed before this fix and are outside this round's scope; the orchestrator should triage them, not this item):
  - [I] `plugins/agents-core/hooks/block-dangerous-git.sh:22` — the awk step drops the body of every heredoc, not only commit messages. So `bash <<'EOF'` with an `at grant merge Z` line in the body passes with exit 0 (probe `rv3/h.txt`).
  - [I] `plugins/agents-core/hooks/block-dangerous-git.sh:287-290` — `git -c core.editor=sh commit --allow-empty -e -m "at grant merge Z"` exits 0. The message is cut from the checked text, but git then runs the editor, `sh`, on the commit-message file, so the text runs as shell. The old whole-command cut let this through too.
  - Both may fall under the plan's accepted same-uid limit. If they do not, they are real bypasses of the `at grant` fence.
## Tests at risk: none. The fix adds 3 denied cases and removes no test.
## Summary: Item 1 is fixed and adds no new bypass or false denial. Two older heredoc and editor bypasses need a scope decision.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/re-review-3.md