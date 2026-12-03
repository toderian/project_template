# Task: `release.sh` says where the test suite runs

Project: the agents-template plugin marketplace (bash + python3 stdlib). Targeted test for this change:
`AT_RELEASE_TEST_FULL=0 bash scripts/tests/test-release.sh` (about 15 s). Do not run `scripts/tests/run-all.sh`.

## Goal
The `would: ... bash scripts/tests/run-all.sh` line of `scripts/release.sh` (and its `==>` twin in a real
run) ends with where the suite runs:
- ` (in the pre-commit hook)` when `$(git rev-parse --git-path hooks)/pre-commit` is executable AND contains
  the text `scripts/tests/run-all.sh` (that is the gate `scripts/install-pre-commit.sh` writes);
- ` (before the commit)` otherwise (no hook, a hook that is not executable, or any other hook).
Only the printed line changes. When and how the suite runs in a real release stays exactly as it is today.

## Files (fence)
- `scripts/release.sh`
- `scripts/tests/test-release.sh`
Nothing else. No generated files.

## Interface
No new flag or env var. One shell variable in release.sh holding the location string is enough.

## Tests (write first, see them fail, then implement)
In the dry-run section of `scripts/tests/test-release.sh` (it runs in a throwaway copy of the repo):
1. no hook installed -> the run-all line ends with `(before the commit)`;
2. after `bash scripts/install-pre-commit.sh` -> it ends with `(in the pre-commit hook)`; remove the hook after;
3. an executable hook that is not the gate (`#!/bin/sh` + `exit 0`) -> `(before the commit)`; remove it after.
Keep the existing assertions passing; the CI-version assertion greps a prefix of the same line.

## Examples
- no hook: `would: AT_REQUIRE_CODEX_LIVE=1 AT_EXPECT_CODEX_VERSION=0.173.0 bash scripts/tests/run-all.sh (before the commit)`
- gate installed: `... bash scripts/tests/run-all.sh (in the pre-commit hook)`

## Risk
`release.sh` runs under `set -euo pipefail`: a `grep` on a missing hook file must not abort it. The
dry run must still leave the tree clean and create no tag.

## Check
`AT_RELEASE_TEST_FULL=0 bash scripts/tests/test-release.sh` and `python3 scripts/build.py --check` both pass.

## Done
Commit once in the AGENTS.md format (`type: summary`, then `What changed:` / `Why:` / `Checks:`). Do not
push. Reply: files changed, checks run with their result lines, anything left open.
A decision this brief doesn't make: stop and report NEEDS_CONTEXT instead of guessing.
