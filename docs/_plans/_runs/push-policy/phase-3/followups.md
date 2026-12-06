# P3 follow-ups not fixed (after re-reviews and fix round 2)

Fixed in round 2: re-review I1 (`at.py pr merge`) and M3 (duplicate put_rules); security 1 (redirect word), 2 (read-only exemption), 3 (`-Bm`, `-m runpy`), 5 (URL with no identity), 8 (`--no-ask` in a comment).

## From re-review-1.md
- M2 block-dangerous-git.sh:505-512: `sed -n` on the grant hook script and `python3 -m py_compile lib/grants.py` are refused; add `sed|awk|nl|less` to the :506 allowlist and anchor the `grants\.py` alternative to a verb or `-m`. The Read tool still works.

## From re-review-1-security.md
- 3 (rest): glob spellings of the grant hook and `grants.py` names pass the fence; paths built from variables stay the accepted residual.
- 4 [M]: `python3 - \` then `<<'EOF'` on the next line drops the heredoc body from the fence; join backslash-newline lines first.
- 6 [M]: every unresolved push uses the key `push|-|<b>`, so a yes for repo A also passes the same unresolved form for repo B within 10 minutes.
- 7 [M]: a recorded one-use yes sends no `at notify`/systemMessage, so a forged yes leaves no trace.
- 9 [M] (pre-existing): `git "push"`, `\git push`, `git -P push`, `bash -c "x; git push"`, `bash -c 'git -C r push'`, `bash <<EOF` with a push body, `echo main | ...` still skip the push check.
- 10 [M]: `XDG_STATE_HOME=$t at pr merge` reads a relocated store; deny `XDG_STATE_HOME=`/`HOME=` before `at pr merge`.
- 11 [M]: stack-lease force push never calls `require_confirmed`, so an owner deny on that branch does not apply (armed runs only).
- 12 [M]: a repo script or make target that pushes (`make release`, `./deploy.sh`) is outside the hook; `g=git; $g push` skips a deny; Codex `agent_id` untested.

## Residuals documented in findings-1.md
Script written to disk then run; indirect pr_merge call inside a subagent; git aliases and string concatenation; `bash -c "x; git push"`; Codex `agent_id` untested. Also left by the implementer: delete rule narrower than the plan; merge message says "under grant" for a rule allow or yes; live-check rows for custom allow/deny/hub not run live.
