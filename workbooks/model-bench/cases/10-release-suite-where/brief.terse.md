In this repo, `scripts/release.sh --dry-run` prints the test-suite command it would run but not where it
runs. Make the dry run also say whether the suite will run in the pre-commit hook (when this repo's own
pre-commit gate is installed) or before the commit. Add a test for it. Don't push.
