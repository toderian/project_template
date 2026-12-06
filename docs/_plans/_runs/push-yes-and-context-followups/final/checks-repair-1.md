# Checks, final repair 1

- Revision: HEAD 481eaf5 plus the uncommitted repair (6 files, diff-repair-1.patch).
- `python3 scripts/build.py --check`: build: ok.
- `bash scripts/tests/run-all.sh` (via at job run --wait): run-all: ok. Counts:  test-at: 855 passed, 0 failed; test-release: 39 passed, 0 failed;
