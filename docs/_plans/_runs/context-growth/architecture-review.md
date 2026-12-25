**Verdict: REVISE.** Composite 2.6: assumptions 2, scope 4, existing solutions 2 (repo search only), minimalism 3, uncertainty 2. Paths are relative to `.`; C = `plugins/agents-core`.

1. phase 1: correct "Nothing in the template shows these numbers", and reuse the existing boundary and usage parsing or say why not — `C/lib/task_usage_compaction.py:67-74`, `scripts/study/session_spend.py:41-66`
2. phase 1: remove the session-specific scratch path from the plan and brief before committing (breaks A7), and add a leak search as A7's check — `docs/_plans/context-growth.md:78`, `docs/_plans/_runs/context-growth/phase-1/brief.md:28,56`
3. phase 2: name what else moves out. The text the plan keeps (before step 0, step 5, Limits to end) is already at least 18,000 characters, before the short entries for moved steps — `C/skills/execute-plan/SKILL.md:1-91,187-294,396-413`
4. phase 2: replace "read once" with "re-read the current step's reference after a compaction"; only skill text is re-attached, so moved final-round rules would be lost — `docs/_plans/context-growth.md:93,99-101`
5. phase 2: make the reminder's re-attach claim Claude-only or conditional, because Codex runs the same hook; keep the literal `agents-core:execute-plan` — `C/hooks/hooks.codex.json:87-91`, `scripts/tests/live/e2-compaction.sh:35`
6. phases 2-3: add a character count and `test_codex_compat.py` to phase 2's checks, and name that test as phase 3's validator, with an oversize failing case — `scripts/tests/test_codex_compat.py:39-48`
7. phase 4: raise the 120,000-token fixture above 170,000 in every case; the no-coordinator and Codex cases would otherwise pass without testing anything — `C/hooks/tests/test-hooks.sh:2491,2511-2516`
8. phase 5: define where a dispatch-first reply is saved (e.g. `.local/threads/`) and what happens if the save fails; today only an armed run has a directory — `C/hooks/require-subagent-status.sh:75-79`
9. phase 5: add a shared mode helper and `dispatch-mode.sh` to `Files:`; that script exits on any payload with an `agent_id`, and `armed_states` ignores `kind=DONE` — `C/hooks/dispatch-mode.sh:35,41-49`, `C/hooks/require-subagent-status.sh:37-50`
10. phase 5: cover a long role reply with no status line (its second stop passes whole, unsaved), and reword A5's "pass unchanged", since unarmed `Report:` replies are already shortened — `C/hooks/require-subagent-status.sh:76,127-133,140-151`

## Status: DONE_WITH_CONCERNS
Report: docs/_plans/_runs/context-growth/architecture-review.md