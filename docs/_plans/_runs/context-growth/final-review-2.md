## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 4 (C:1 I:0 M:3)
1. [C] (diff) plugins/agents-core/hooks/require-subagent-status.sh:67 — In dispatch-first mode, a subagent in a linked worktree gets its long reply saved under that worktree's ignored `.local/threads/`. Ignored files do not keep a worktree dirty, so automatic cleanup or `git worktree remove` deletes the only full copy. The parent is left with 15 lines and a dead `Saved:` path. Save to the main checkout or the guard directory when the cwd is a linked worktree, and test that case.
2. [M] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:92 — "Never ask about a hub PR" was an unconditional step 8 rule. It now sits only in the paragraph that opens "When the owner delegated review decisions", and `references/final-steps.md` no longer has it. A run without delegated review can read it as not applying and ask the owner about the hub PR.
3. [M] (diff) plugins/agents-core/lib/context_doctor.py:10 — The 170k coordinator budget ignores the model window and `autoCompactWindow`. With a 200k-window model, or a checkout window at or below 170k, auto-compaction can fire first. `Run: HANDOFF` is then never reached, where the 110k budget reached it.
4. [M] (diff) plugins/agents-core/hooks/require-subagent-status.sh:190 — In an armed run, long replies with no status line, and second-stop long replies, are now written to `<run dir>/replies/`. Phase commits stage that directory, so raw output or a secret in such a reply, previously only warned about, can now be committed.
## Evidence
- Finding 1: `reply_dir` takes `rev-parse --show-toplevel` of the payload cwd (lines 67-69). `subagent-protocol/references/dispatch-details.md` states that the file "goes away with the worktree". `CHANGELOG.md` promises the full text under that path. Before this change the parent received the whole reply in such sessions.
- Finding 1 limits: not reproduced. It assumes the SubagentStop `cwd` is the subagent's worktree, as that reference says, and that the harness removes an unchanged agent worktree.
- Finding 3: `guard_budget` returns `COORDINATOR_BUDGET` before it looks at any window (lines 23-28). The seed window of 300000 is safe only where the model window is well above 170k. The exact auto-compact trigger was not measured.
- Skill split: I compared the removed and added text of the three split skills in the diff. Finding 2 is the only rule whose scope I saw change.
- Profiler: I read `context_profile.py` in the diff for quoted transcript text and for malformed input. I found no concrete failing case.
- Dispatch-first refactor: `dispatch-mode.sh` still exits 0 when the helper is missing. Owner-session and session-file precedence are unchanged.
- No tests were run; the review is read-only and static.
- Consequences 1: `mode_on` keeps its meaning for its callers in `dispatch-mode.sh`. `cap_check` now also returns after `cap_pass`, and both call sites then `echo '{}'`. The `guard_budget` signature is unchanged.
- Consequences 2: `dispatch_mode_on` fails closed for a bad session id, a non-owner session or a missing cwd. `reply_dir` falls through to the guard directory when `check-ignore` fails.
- Consequences 3: newly reachable writes are `.local/threads/`, the guard `replies/` and more files in the run `replies/`, created with umask 077. See findings 1 and 4.
- Consequences 4: the other path that loses the same text is worktree cleanup (finding 1). Armed runs are not affected, because their directory comes from the run marker, not the cwd.
- Consequences 5: a failed save returns 1 and the reply passes whole. Nothing is redacted before a save.
- Consequences 6: the mode-cap tests fail if dispatch-first is not capped, an off file is ignored, the saved bytes differ or an unsafe id is used as a file name. The size test fails at 18,001 characters. The budget tests fail at a 110k budget (169,999) or with no budget (170,001). The profiler tests fail if a secret in a quoted assignment is printed as the command word. No test covers a linked-worktree cwd.

Report: docs/_plans/_runs/context-growth/final-review-2.md