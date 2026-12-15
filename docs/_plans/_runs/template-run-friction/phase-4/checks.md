# P4 checks
`bash scripts/tests/run-all.sh` on the dirty tree (HEAD 74a1f75 plus 3 P4 files), job p4-run, 366s: exit 0, "run-all: ok".
test-hooks 1219 passed, 0 failed; test-at 857 passed, 0 failed; test-release 17 passed, 0 failed. test-codex-live ok (installed Codex 0.174.0, no pin mismatch).
(The "peer codex (reviewer): FAIL" line in the log is a test fixture, not a suite failure.)
