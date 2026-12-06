# Open items (one line each, with source)

Source status notes: phase-2 review findings 1-3 and security 1, 2, 4, 6 (cleanup) were fixed in P2 fix round 1 (state.md Verdict line); the fix round was not re-reviewed. Items below marked "carried" were passed to P3 and not shown as closed in any file.

## phase-2/review.md
- None open (3 findings, all fixed in fix round 1 per state.md; fix round not re-reviewed).

## phase-2/security.md
- [M] 3 (carried to P3): `git_rules.grants.set_rule` / `import git_rules` pass the hook fences; P3 was to fence them (phase-2/security.md). Closure not recorded.
- [M] 5 (carried to P3): rule key normalization (mixed-case or `.git` key never matches, silent) (phase-2/security.md; state.md Note).
- [M] 6 (partial): `set_rule` does not use `_write_all`; no by/how/line/ts provenance; concurrent writes can lose an update (phase-2/security.md). Only temp-file cleanup is recorded as fixed.
- [M] 7 (pre-existing): `at.cmd_grant` / `import at` route passes the fence (phase-2/security.md).
- Residual (accepted): store path built from variables; `XDG_STATE_HOME=<dir> at pr merge` (phase-2/security.md).
- P3 question: default branch named outside main/master/develop (`trunk`) reads allow (phase-2/security.md).

## phase-3/followups.md
- M2: `sed -n` on the grant hook script and `python3 -m py_compile lib/grants.py` refused; widen the allowlist (re-review-1.md).
- Sec 3 (rest): glob spellings of grant hook / `grants.py` names pass the fence (re-review-1-security.md).
- Sec 4 [M]: `python3 - \` + `<<'EOF'` next line drops the heredoc body from the fence.
- Sec 6 [M]: unresolved pushes share key `push|-|<b>`; a yes for repo A passes repo B for 10 minutes.
- Sec 7 [M]: a recorded one-use yes sends no notify; a forged yes leaves no trace.
- Sec 9 [M] (pre-existing): `git "push"`, `\git push`, `git -P push`, `bash -c "x; git push"`, `bash -c 'git -C r push'`, `bash <<EOF`, `echo main | ...` skip the push check.
- Sec 10 [M]: `XDG_STATE_HOME=$t at pr merge` reads a relocated store.
- Sec 11 [M]: stack-lease force push never calls `require_confirmed`; owner deny not applied (armed runs only).
- Sec 12 [M]: repo scripts or make targets that push, `g=git; $g push`, Codex `agent_id` untested.
- Residuals (findings-1.md): script written then run; indirect pr_merge inside a subagent; git aliases and string concatenation; `bash -c "x; git push"`; Codex `agent_id` untested.
- Left by implementer: delete rule narrower than plan; merge message says "under grant" for a rule allow or yes; live-check rows for custom allow/deny/hub not run live.

## phase-4/review.md
- None open (4 findings, all fixed; re-review-1.md PASS).

## phase-4/re-review-1.md
- None open (2 minor wording points, both corrected after the re-review per state.md; the correction was not re-reviewed).

## Final fix batch leftovers (state.md Note)
- `grants.set_rule` keeps its own temp-file write; the other writers are not 1:1 (state.md).
- `grants.set_hub` still reads the fetch URL, not the push URL (follow-up, state.md).

## state.md Decision lines
- L23 Decision: critique allowance exhausted after round 2; findings applied without a third critique.
- L24 Decision: P1 and P2 run together in one checkout (no lane worktrees).
- L27 Decision: P2 fix round 1 not re-reviewed.
- L32 Decision: unresolved push destinations take the strictest rule of the whole file, not the `*` entry only.
- L33 Decision: live-check rows for custom allow, deny and hub rules stay not run live.
- L36 Decision: P3 fix round 2 not re-reviewed.
- L40 Decision: P4 text net +1 line against a target of about -20.
- No `Ruling:` lines exist in state.md.
