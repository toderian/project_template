## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 3 (C:0 I:2 M:1)
1. [I] plugins/agents-core/skills/execute-plan/SKILL.md:297. The wait loop `until at lease run …; do sleep 60; done` retries on any nonzero exit, not only on exit 3. `run()` in plugins/agents-core/lib/lease.py:185-200 returns the command's own exit code. So a 30-minute suite that fails with exit 1 reruns every 60 s and never stops. The plan's step 2 has the same flaw, and the implementer copied it. Loop on exit 3 only, for example `until at lease run …; [ $? -ne 3 ]; do sleep 60; done`, and then read the real exit code.
2. [I] execute-plan SKILL.md:295. Step 1 item 2 says to run jobs concurrently "up to that resource's limit". That qualifier is missing. The text says only "run those that share none concurrently", so nothing caps how many run at once. The brief asks for every step-1 item to be stated.
3. [M] phase-5/report.md. The report says execute-plan gained "+5 lines". The diff and size.md show +6/-1. The +10/-2 total is correct.

## Evidence
- Step 1: four of the five items are present at SKILL.md:293-296: list the jobs and their resources, write the `Schedule:` line to `state.md`, tell the owner the total, re-estimate at 30% over. The concurrency limit is missing (finding 2).
- Step 2: the syntax `at lease run <resource> --ttl <estimate × 1.5, minutes> -- <command>` matches lease.py. The `run` subcommand takes `--ttl` and splits argv on `--` (lease.py:215-227). Exit 3 means held (lease.py:135). The TTL is multiplied by 60, so it is in minutes (lease.py:61, 85). The brief's correction is applied in both execute-plan and the seed.
- Harness-neutral: no slash-command ids. The peer skill is named once by its full id, only to hand off (`agents-core:execute-plan` step 5.9 at unattended-run:186).
- Duplication: the seed sentence extends "Wait in the shell" without restating it. The new unattended-run line is scoped to "Without a supervisor", so it does not overlap the `at sup need` lease paragraph (lines 176-184).
- Shape: +10 lines added against a limit of 14. execute-plan has 407 lines and unattended-run has 214, both under 500. `test_codex_compat.py` ran 9 tests, all OK.
- Consequences 1-6:
  1. n/a: docs only, no signature changed.
  2. `run()` passes the child's exit code through, which is the cause of finding 1.
  3. The new reachable path is the loop, which can rerun a failing command without end.
  4. The seed sentence has no loop, so it is safe.
  5. On command failure, nothing logs that the loop is retrying.
  6. n/a: no test was added.

Report: docs/_plans/_runs/run-cost-and-owner-signal/phase-5/review.md