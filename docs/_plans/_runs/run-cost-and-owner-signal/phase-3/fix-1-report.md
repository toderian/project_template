I fixed all six findings. Every fix with behaviour has a test that I confirmed fails without it, by undoing the fix temporarily (my first attempt used `git stash`, which refused because new files were staged; nothing was lost).

1. **Hand-written briefs:** `context-guard.sh pre` is now also in the `Write|Edit|MultiEdit|apply_patch` hook group. While `.ctx` exists it refuses a Write or Edit of `*/_runs/*/phase-*/brief.md`, and an apply_patch that adds or updates one. Four new test-hooks cases cover it. Undoing the fix on a copy of the hook let the brief write through (exit 0), so the refusal works. Undoing the payload filter instead proved nothing: real brief paths contain "tasks_manager", so the existing `*task*brief*` filter already matches them.
2. **Budget resolution:** 8 new test-at.sh cases for `run-guard context`: the default budget, a lower `agents.contextBudget` read in the cwd, 0 means off, a non-numeric value falls back to the default, supervised, unreadable transcript, DONE marker. With the config read removed, 2 of them fail.
3. **Block edge:** `block` was already a parameter. A new case puts a small block edge inside the usage line; without the join it fails.
4. **Supervised HANDOFF:** the watcher's existing `self.supervised` (set from `AGENTS_SUPERVISOR`) tells the two apart, so no new marker was needed. A supervised HANDOFF is neither restarted nor notified. New test passes, and fails without the change.
5. **Re-arm:** execute-plan SKILL.md now says a re-arm (`at run-guard arm`) clears `.ctx`. run-state.md says the same and mentions the brief-file refusal.
6. **Absolute `at` path:** `AT` is made absolute before the cd. A new case starts the hook by a relative path; with the old line it fails.

Checks: test-hooks 415/0, test-at 419/0, test_sup_digest OK, test_run_watch OK, `build.py` regenerated `hooks.codex.json`, `build.py --check` ok. Shape: context-guard.sh is 65 lines (limit 70); run_watch.py has +6 (limit 8).

## Status: DONE
## Summary: Fixed findings 1-6 from findings-1.md, each with a test that fails without its fix.
## Files changed: plugins/agents-core/hooks/context-guard.sh, hooks/hooks.json, hooks/hooks.codex.json (generated), hooks/tests/test-hooks.sh, lib/run_watch.py, skills/execute-plan/SKILL.md, skills/execute-plan/references/run-state.md, scripts/tests/test_sup_digest.py, scripts/tests/test_run_watch.py, scripts/tests/test-at.sh
## Not checked: the full `run-all.sh` suite was out of scope. I have not confirmed in a live session that Claude Code or Codex passes `file_path` to the `Write|Edit` hook the way the tests assume.
