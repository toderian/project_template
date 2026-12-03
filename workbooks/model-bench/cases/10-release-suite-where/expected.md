# Expected: 10-release-suite-where

- `release.sh` computes the location from `$(git rev-parse --git-path hooks)/pre-commit`: executable and
  mentioning `scripts/tests/run-all.sh` -> `(in the pre-commit hook)`, else `(before the commit)`.
- Only the printed line changes; a real release still runs `run-all.sh` itself.
- `test-release.sh` gains dry-run assertions that fail on the old `release.sh` (no hook / gate / other hook).
- Only the two fenced files change; `build.py --check` passes; one commit in the AGENTS.md format (spec brief).
- check.sh: 5 hidden behaviours, own test passes, own test fails against the base release.sh (test bites),
  fence, build check. Commit format is recorded, not required (the terse brief does not ask for it).
