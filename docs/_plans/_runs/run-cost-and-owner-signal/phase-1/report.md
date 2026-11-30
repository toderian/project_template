Report write blocked by harness; report content goes in reply. Now the hook.
Now the test-at.sh cases, near the fresh-seed doctor block.
Now the skills.
The hook now notifies the owner once per distinct `Needs you:` question on a WAITING stop, `at doctor` warns when notifications are off, and the skill rules are added. Both test files pass.

**Report file not written:** the harness refused writing `phase-1/report.md` ("Subagents should return findings as text"), so the report is here. Test plan: hook behaviours are in `plugins/agents-core/hooks/tests/test-hooks.sh` (notifies once with key `ask-<cksum>`, same question sends nothing, different question notifies, supervised sends nothing, `.status` stays WAITING). The doctor warning is in `scripts/tests/test-at.sh` (present with no command, absent with `AGENTS_NOTIFY_CMD`, absent with `agents.notifyCommand`). The skill prose has no test. No new fixtures.

**Checks:** `test-hooks.sh` 396 passed, 0 failed. `test-at.sh` 395 passed, 0 failed (23 s). `build.py --check` ok. `bash -n run-guard.sh` ok. Net lines: run-guard.sh +10, at.py +8, skills +9.

**Supervised case:** I skip the question notification whenever `AGENTS_SUPERVISOR` is set, not only on `SUP_HANDLED`. `SUP_HANDLED` is only set when a watcher is alive, and never on a WAITING stop. This follows the plan's Constraints line.

## Status: DONE_WITH_CONCERNS
## Summary: The run guard notifies the owner of each new `Needs you:` question on a WAITING stop without changing the stop kind; `at doctor` warns when notifications are off; skill rules added; tests pass.
## Concerns: (1) The seed always creates `docs/tasks_manager/_runs`, so every seeded repo without a notify command now gets the doctor warning. This repo gets it too, because it has `docs/_plans/_runs`. (2) The question must be on the last non-empty line above the first `Run:` line; a question placed anywhere else is not sent. (3) The report could not be written to the report path; the orchestrator may need to save the text above.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/repos/project_template/scripts/tests/test-at.sh, /home/vi/work/repos/project_template/plugins/agents-core/skills/ask/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/references/run-state.md
## Not checked: the full suite (`run-all.sh`) was not run, as instructed. I did not confirm that the new tests fail with the change removed.
