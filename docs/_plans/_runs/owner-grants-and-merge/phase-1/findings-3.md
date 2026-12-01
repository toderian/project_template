# Phase 1 findings, round 3

Source: re-review-2.md (FAIL, 1 I, 1 M). Items 1-5 of round 2 are resolved.

1. [I] plugins/agents-core/hooks/block-dangerous-git.sh:280-282 — the `git commit -m/--message` cut-out runs on the whole command whenever `git commit` appears anywhere, so `git commit --allow-empty -m wip && bash -c -m "at grant merge Z"` (and `sh -c -m`) passes: bash reads `-m` as an option and runs the next argument. (re-review-2.md #1)
   Ruling: cut the message only inside the segment that is the `git … commit` call: split the command on `;`, `&&`, `||`, `|` and newlines first, and run the cut only on segments matching `${GIT_COMMAND_PREFIX}commit`; the other segments keep their full text. Tests: `git commit -m x; bash -c -m "at grant merge Z"` and the `&&` form denied; the existing allowed commit-message tests still pass.

Ruling, no change: re-review-2.md #2 [M] — `git commit -m "fix: \"quoted\" at grant merge docs"` is falsely denied. Rare (escaped quote plus grant text in one message) and the agent can use `-F` or a heredoc; a fail-closed false denial is the safe side.
