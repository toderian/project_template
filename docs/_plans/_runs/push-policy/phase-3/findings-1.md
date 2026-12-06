# P3 blocking findings and fix round 1

Sources: phase-3/review.md (FAIL, C:0 I:5 M:4), phase-3/security.md (FAIL, C:4 I:4 M:5).

## security.md
- C1 (finding 1) unresolved destination reads the looser "*" entry.
  Fix A: wrappers (timeout, nice, time, command, bare env) stripped and resolved; every other unresolved form takes git_rules.strict() = strictest of every entry, "*" and the default; hub allow never applies to an unresolved push.
- C2 (finding 2) plain_branch accepts shell-rewritten words.
  Fix B: raw token must match ^[A-Za-z0-9._/-]+$ (refspec ^[A-Za-z0-9._/:-]+$), else deny_literal; pure redirect tokens skipped.
- C3 (finding 3) agent can forge the owner's yes through unfenced doors.
  Fix C: fence on any command naming owner-grant.sh except read-only verbs; on grants.py prompt|yes|park|answer; python -m grants|git_rules|at, runpy, spec_from_file_location, exec naming grants or git_rules; heredoc bodies fed to a code runner are checked.
- C4 (finding 9, pre-existing) quoted or wrapped git forms skip every rule.
  Fix G: `"git" push`, `(git push`, backtick, `bash|sh|zsh|dash|ksh -c` and `eval` followed by git push are denied; quoted text of echo/grep/commit -m still passes.
- Important and minor: Fix H: userinfo dropped from the key; (push|mirror) regex; owner prompt deletes yes/<sid>.json; `yes take || deny_push` atomic; -qd seen as delete. Fix E covers the merge yes key. Fix C covers heredoc bodies (finding 11).

## review.md
- I1 remote edit earlier in the command is not an ENV_SHAPE.
  Fix D: `git config` or `git remote add|set-url|rename|remove|rm` earlier in the command makes a later push unresolved.
- I2 subagent can park or use the parent's merge yes.
  Fix E: pending and yes keyed by the exact PR URL; `at pr merge --no-ask`; a subagent's `at pr merge` without --no-ask is denied by the hook; park() refuses over a live pending entry of another key.
- I3 missing destination-gap tests and I4 missing merge_gated tests.
  Fix F: tests added: dest: cases (pushurl, several push URLs, insteadOf, @{push}, URL and scp argument, --repo), merge_gated cases in test-at.sh, custom allow/deny, force push under allow, Yes class in test_git_rules.py.
- I5 live check incomplete: not run live; see the Decision in state.md.
- M7 `timeout 5 codex exec resume` passes: Fix I: wrapped `codex exec resume` denied.

## Left as follow-up by the implementer
Stack-lease force push does not call require_confirmed; `XDG_STATE_HOME=$t at pr merge` reads a relocated store; delete rule narrower than the plan; merge message says "under grant" for a rule allow or yes; live-check rows for custom allow/deny/hub not run live (unit tests cover them).

## Residuals
Script written to disk then run; indirect pr_merge call inside a subagent; git aliases and string concatenation; `bash -c "x; git push"`; Codex `agent_id` untested.
