# Follow-ups of the context-growth run

Nothing here is fixed in this run.

1. The 170,000-token coordinator budget ignores the model's context window and a repository `autoCompactWindow`, so a compaction can come before the handoff. Source: final review 2, finding 3; `Ruling:` in `state.md`.
2. An armed run saves subagent replies in `replies/` under the committed run directory (`reply_dir` in `plugins/agents-core/hooks/require-subagent-status.sh`, `plugins/agents-core/lib/task_run.py:1250`). Source: final review 2, finding 4; security seat, pre-existing item.
3. Nothing prunes saved replies. Source: this run.
4. `sup_event()` in `plugins/agents-core/lib/run_watch.py` kills the event writer after 8 s and never retries. Source: this run.
5. `harness_pid()` in `plugins/agents-core/lib/grants.py` gives `ps` 5 s; under machine load the `test-at.sh` merge-rule case ("--no-ask neither parks nor takes a yes") fails. Source: commit runs of this run.
6. Fixed waits remain in `scripts/tests/test_lease.py`, `scripts/tests/test_run_watch.py` and the `run-guard.sh` cases of `plugins/agents-core/hooks/tests/test-hooks.sh` (two `typed: supervised` cases and the held-lock wait failed once under load). Source: `final/repair-1-report.md`, commit runs.
7. Thin size margins under the 18,000-character limit: `agents-core:unattended-run` 17,856 and `agents-tasks:knowledge-base` 17,805. Source: phase 3, validation.
8. An owner read `Run: WAITING` as waiting for their input. The line could say that the wait is on a worker. Source: owner message during this run.
9. Audit items never in this plan: a main-thread read meter; a line after each compaction; a screenshot rule; a delegation step in `agents-tasks:cross-repo-pr-review`; the 150,000 default of other armed runs. Source: plan, "Decisions".
10. Pointers: `phase-1/followups.md`, `phase-2/followups.md`, `phase-5/followups.md`, the Minor findings of `final-review-1.md`, `final-review-security.md` and `prereq-run-watch-test/review.md`.
