# Final followups

Non-blocking findings and open items. Release and after-release items first.

- Release note must say the coordinator budget is on by default for Claude Code (CHANGELOG has no entry yet).
- Live probe after `at update` and a restart: the two-phase plain-plan probe from the plan's "After release" section, including the `Agent` matcher in a live session.

From final-review-1.md:
- [M] grants.py net +37 against the plan's +35; justified in phase-1/followups.md.
- [M] named-yes behaviour tested at both `test-hooks.sh` and `test_git_rules.py` (shrink); not worth a round.

From final-review-2.md:
- [M] hooks.codex.json:21: the Codex `Agent` PreToolUse matcher is probably dead; drop it or keep it harmless.
- [M] context-guard.sh:56: `inflight` assumes the status sits in the second column of a state.md row.
- [M] block-dangerous-git.sh:301: the plugin path in the printed `at.py grant rule` command is unquoted.
- [M] grants.py:2067: a branch named `v2` is accepted in both `v2` and `2` forms; harmless, `PUSH_KEY` binds the yes.

From final/re-review-1.md:
- [M] at.py:1693: `AGENTS_CODEX` is a hidden env-var channel; a hook command word would be more explicit.

Open items in the phase files (pointers):
- phase-0/followups.md: accept an absolute `Report:` path inside an armed root.
- phase-1/followups.md: grants.py size; "go to master" false accept; the "no" list gaps; key lacks the source ref; agent-chosen ref names; filler-word test coverage; re-park with same branch plus new tag; `harness_pid()` runs `ps` twice; `# P1` comment noise.
- phase-2/followups.md: bare `at grant rule` in the BLOCKED message; unquoted path in `PARKED:`; the printed command is a template for `.` and `allow`.
- phase-3/followups.md: over-cap replies land in the tracked `_runs/<id>/replies/`; no test for the marker-branch silence; last armed run wins; the cap needs `agent_id`.
- phase-4/followups.md: no CHANGELOG entry; the `Agent` matcher is dead in Codex; no live-session check. Its line saying an armed Codex coordinator gets 110k is superseded by commit 1d70afa.
