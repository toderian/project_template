# Follow-ups — template-run-friction

Minor findings from both final reviews and the phase follow-ups. None blocks the release.

## Final review 1 (final-review-1.md)
- test-hooks.sh:1430-1432 covers a current and a stale receipt only; "no receipt" and "state file edited after the receipt" have no tool-gate case.
- require-subagent-status.sh:106 the note strip also cuts a path that contains " (" (rare; only a parenthesised note is stripped).

## Final review 2 (final-review-2.md)
- build.py:82 the `Agent` matcher drop in `render_codex_hooks` has no direct test; `build.py --check` and the counts in test-codex-live.sh:100,107 catch a revert.
- block-dangerous-git.sh: a plugin path containing `'` would break the quoted command (rare).
- require-subagent-status.sh:106 a path with " (" is truncated (rare).

## Phase follow-ups
- P1: SKILL.md:318 uses `RUN/`, which the skill does not define; `_runs/<TASK-ID>/replies/` is clearer.
- P2: the new test runs only Bash (Write shares the gate path). Receipt is an unkeyed sha256, forgeable by any writer (pre-existing). The fence may open while a background closeout worker runs (accepted race).
- P4: plugin path with a single quote breaks the quoted command (documented, not fixed).
- P5: test-at.sh:521-526 two assertions in one block; `agents.peers` config leaks only if the arm call aborts.
- P6: report rules out 3 of 7 listed skips (set -C, cd -P, prefix, cwd/code_repo skips not named as checked); a note without parentheses after the path still skips the save, with no logging.

## Owner actions
- The live probe of the context guard after `at update` has not run.
