# Phase 5 report

## Test plan
Docs only: run-all.sh (skill line-count and harness-neutral checks).

## Changes
- execute-plan SKILL.md step 5.9: +6/-1 lines: batch schedule (`Schedule:` line, owner told the total, re-estimate at 30% over) and `at lease run --ttl <estimate x 1.5, minutes>` with a background wait loop on exit 3.
- unattended-run SKILL.md: +2 lines: without a supervisor, lease + Schedule, pointing at execute-plan step 5.9.
- seed AGENTS.md "Wait in the shell": +1 sentence on `at lease run`.
Total +10/-2 (limit 14).

## Status: DONE
## Summary: Phase 5 rules written in three docs, within Shape.
