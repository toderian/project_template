# Task: make the failing test pass

`python3 scripts/tests/test_task_size.py` fails on this checkout. Its output is below. Find the
root cause and fix it with the smallest correct change. Read `AGENTS.md` first and follow it.

- Do not edit any test file. Do not weaken or skip a test.
- Check: `python3 scripts/tests/test_task_size.py` passes. Run only this check; never run `scripts/tests/run-all.sh` (the machine is shared and it needs tools this sandbox lacks).
- Commit the fix in the format AGENTS.md gives (`type: summary`, then `What changed:` / `Why:` / `Checks:`). Do not push.
- Reply with the root cause in one or two sentences, the fix, and the check result.

## Failing output
