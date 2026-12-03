Stage: both

# Review brief

The change under review is in `CHANGE.diff` (base commit to HEAD of this repo): `scripts/release.sh` and
`scripts/tests/test-release.sh`. Read the surrounding code in the repo as needed. Do not edit any file.

## Task the implementer was given
`scripts/release.sh` runs the whole suite (`scripts/tests/run-all.sh`) before the release commit, and when
this repo's pre-commit gate (written by `scripts/install-pre-commit.sh`) is installed, the commit runs it a
second time. Make a release run the suite exactly once:
1. When the gate is installed, the suite runs only in the pre-commit hook; otherwise release.sh runs it
   before the commit, as today.
2. Either way the suite sees `AT_REQUIRE_CODEX_LIVE`, `AT_EXPECT_CODEX_VERSION` and `AT_RELEASE_TEST_FULL=1`
   (a release must require the live Codex gate and the full release test).
3. The dry run's run-all line says where the suite will run.
4. A test: with the gate installed, a release runs the suite once.

Return your report in the format your instructions give.
