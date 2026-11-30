# Phase 3 findings, round 1

All three reviews PASS. These are fixed in one round instead of ruled. Sources: review-spec.md (S), review-quality.md (Q), review-security.md (X).

1. [I] (S1) A hand-written brief is never refused. Without agents-tasks, `brief.md` is written with the Write tool (SKILL.md ~230, run-state.md ~194), so the `.ctx` refusal of `at task brief` does not stop a new phase. Fix: while `<session>.ctx` exists, also refuse a Write/Edit whose file_path matches `*/_runs/*/phase-*/brief.md`, through the existing PreToolUse `Write|Edit` matcher in hooks.json (a `context-guard.sh pre` entry there, or the same script reading tool_input.file_path). Same text, exit 2. Test: refused with `.ctx`, allowed without.
2. [I] (Q1) Budget resolution in `at run-guard context` (at.py ~1451-1470) is untested: `git config agents.contextBudget` read in the right cwd, `0` = off, a non-numeric value → default, a DONE marker → 0. Add test-at.sh (or hook) cases for at least: a configured lower budget triggers, 0 never triggers.
3. [M] (Q2) test_sup_digest does not prove the block-edge join: make the reader's block size a parameter (default 256 KB) and add a small-block case where the target usage line straddles a block edge.
4. [M] (Q4) run_watch's new HANDOFF branch also catches a supervised HANDOFF (run-guard writes kind=HANDOFF there too) and notifies the owner, where run-guard deliberately stays silent. Fix: a supervised HANDOFF is neither resumed nor notified by the watcher (tell the two apart by whatever the status/marker already records; if nothing does, write a marker in the supervised branch's .status text and say so). Test it.
5. [M] (Q5) The skill text does not say `.ctx` stays until a re-arm. Add half a sentence in execute-plan SKILL.md's context-budget paragraph: re-arming (`at run-guard arm`) clears it.
6. [M] (X2) context-guard.sh builds AT from a possibly relative `dirname "${BASH_SOURCE[0]}"` and uses it after `cd "$CWD"`. Make it absolute before the cd, as notify_owner does.

Not to fix (ruled): Q3 (whole-payload case filter costs one jq fork, no python); X1 (session can write its own .ctx — no privilege beyond `at run-guard disarm`); S2 (orchestrator updates the D1 line); S3 is item 2.
