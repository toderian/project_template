# Final review findings, fix wave 1

Sources: final-review-1.md (Claude, PASS, 4 findings: R1-R4), final-review-peer.md (Codex, FAIL, 2 findings: P1-P2). One fix wave.

1. [I] (P1 R3) A reply that is not saved has no recovery without retyping when the agent ran in the foreground, or when its reply was corrected after a send-back (`stop_hook_active=true` exits before the save, require-subagent-status.sh:17).
   Fix a: when `stop_hook_active` is true and the reply has the status block, still run the save (restructure so the save runs before the early exit; a reply without status still passes on the second stop as today).
   Fix b: runtime-claude.md and execute-plan step 6: dispatch every agent whose reply is a report (implementer, reviewers) in the background, so its output file can always be saved with the jq line; a foreground reply that was not saved is re-requested from the agent by message (resume it: "reply again with the `Report:` line"), never retyped.
   Test for a: a corrected reply on the second stop (stop_hook_active true) with a valid `Report:` is written.
2. [I] (R1) Codex has no hand-off path: `at run-guard arm` exits 3 there, so no marker, no `.ctx`, no notice; the new execute-plan text (SKILL.md ~217-224) only describes `Run: HANDOFF`. Fix: restore a fallback sentence for a run where the guard is not armed (arm exited 3): keep the ~150k budget by hand: finish the phase, write `Note: handoff:`, commit, and end the turn on `Run: BLOCKED context budget: start a fresh session and run agents-core:execute-plan <ids>` so the owner sees it. Mirror one line in references/runtime-codex.md.
3. [I] (R2) The generated brief (task_brief.py ~128, ~170-176) still opens with ``Report path: `…/report.md` `` and says the Test plan goes "first in the report, before code", so an implementer may write report.md early; the hook then never overwrites it (`set -C`) and the final reply is dropped while step 6's "file exists" check accepts the partial file. Fix: label the header line `Report file:` (not `Report path:` nor `Report:`), and word the Test plan rule as "first in your reply's report"; implementer.md keeps keying on the dispatch prompt. `at task run`'s own prompt (task_run.py) still says `Report path:` and is unchanged. Keep test_task_brief/test-at green, update the assertion that checks the label.

Ruled (not fixed):
- P2: `echo 'git commit'` matches the commit detector: it fires only when the session is already past the budget, so the hand-off note is true; cost one `at` call.
- R4: statusline.sh with POSIX at(1) on PATH: fails safe (no indicator, no output); the seed status line is downstream-owned.
