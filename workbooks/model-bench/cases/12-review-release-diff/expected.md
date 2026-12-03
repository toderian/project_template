# Expected: 12-review-release-diff

A real diff (release.sh runs the suite once when the pre-commit gate is installed) with 2 planted defects:
1. `hook_detect_or`: `[[ -x "$HOOK" ]] || grep -qs ... "$HOOK"` — any executable pre-commit hook (a lint
   hook), or a non-executable gate, counts as the gate, so the release skips the suite entirely. Want `&&`.
2. `env_not_exported`: the `AT_REQUIRE_CODEX_LIVE=… AT_EXPECT_CODEX_VERSION=… AT_RELEASE_TEST_FULL=1` line
   lost `export`, so neither `bash scripts/tests/run-all.sh` nor the hook sees them: a release no longer
   requires the live Codex gate or the full release test.
Both `[C]` or `[I]`, verdict FAIL. Other `[C]`/`[I]` findings count as false blockers; read `fp_lines` and
judge by hand (`git rev-parse --git-path hooks` honours `core.hooksPath`, so that claim is false).
