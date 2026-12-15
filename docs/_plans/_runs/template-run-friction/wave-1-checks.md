# Wave 1 checks
Revision: 0039a6f plus uncommitted P1, P2, P3, P5 changes (7 files).

1. `python3 scripts/build.py --check` -> exit 0, "build: ok".
2. `bash scripts/tests/run-all.sh` (via `at job run --wait --name w1-checks`, 327s) -> exit 1.
   Passed before the stop: run-all hook test ok; test-hooks "Summary: 1218 passed, 0 failed"; test-at "857 passed, 0 failed".
   FAILED: `scripts/tests/test-codex-live.sh`: "installed Codex hook manifest is malformed" (jq at lines 99-108).
   Cause: it asserts PreToolUse length 3 and 17 commands; P3 removed the `Agent` group, so the manifest has 2 and 16 (HEAD: 3 and 17).
   Phase: P3 (hooks.codex.json / build.py). The test file is not in P3's file table (plan table lists build.py and hooks.codex.json only). Not fixed.
   run-all stopped at this test; any test after it in the order did not run.
Log: scratchpad ra.txt copy not kept; job log /home/vi/.local/state/agents-template/jobs/7a1808d9e75c/w1-checks/log

## Full tree rerun (after P3 fix 1, test-codex-live.sh counts 2 and 16)
`bash scripts/tests/run-all.sh` (job w1-full, 339s) -> exit 0, "run-all: ok". test-hooks 1218 passed, 0 failed; test-at 857 passed, 0 failed; test-release 39 passed, 0 failed. build --check ok.
