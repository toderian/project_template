# Final checks

- HEAD: 481eaf5 (range 20a58a4..481eaf5; P4 code commit 5f3b720).
- `bash scripts/tests/run-all.sh` at HEAD: the pre-commit hook ran it for 481eaf5 and for 5f3b720 and both ended `run-all: ok`; a manual run before 5f3b720 also ended `run-all: ok` (17 release tests passed).
- `python3 scripts/build.py --check`: `build: ok`.
- `scripts/release.sh 1.29.0 --dry-run` (exit 1): `release: working tree is not clean; commit or stash first`. Cause: untracked `docs/_plans/_runs/push-yes-and-context-followups/research-autocompact.md` (plus uncommitted state.md and the final/ and size.md files written for this package). Nothing was changed. The CHANGELOG heading was not reached.
