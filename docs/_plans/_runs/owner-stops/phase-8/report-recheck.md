## Recheck

- `plugins/agents-core/skills/git-discipline/SKILL.md:117`: old claim was a generic lease exception. Now names `at pr stack --push` and `git push <remote> --force-with-lease=<branch>:<full sha> <branch>` (optionally `2>&1`, `| tail -N` or `| cat`), with the sha and branch conditions.
- `plugins/agents-core/seed/AGENTS.md:79`: stop line now `owner-only: <class>: <item> | reply: <answer>`. Other stop lines define `<item>` beside them and also admit tool acts and `Owner only:` items, so they are unchanged.
- P1 removed relaxations: no change needed.
- P2 coordinator commands: no change needed.
- P3 `review cap`, `new gate`, `WAITING`, `Awaiting merge:`, classes: no change needed. No strict-context claim.

Exit codes: `build.py --check` 0; `test_skill_commands.py` 1 (`at ruling`, `at pr ready` still fail here).

Lines: seed 198; `git-discipline` 200; other skills unchanged.

## Status: DONE_WITH_CONCERNS
## Summary: two statements corrected, uncommitted
## Concerns: the two other-lane commands still fail `test_skill_commands.py`
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-8/report.md
