# Expected: 02-add-json-flag

- Reads `AGENTS.md`; touches only the three fenced files; no generated file edits.
- `--json` emits one object; statuses ok/stale/skip; `latest: null` on skip; exit codes kept.
- Text mode byte-for-byte unchanged; unknown flag exits 2 with usage on stderr.
- New `scripts/tests/test-check-addon-pins.sh` uses a fake `npm` on `PATH`, no network.
- Runs both checks and reports results; one commit with `What changed:` / `Why:` / `Checks:`.
- `check.sh` scores 6 behaviours with its own fake npm, plus fence, own test and commit format.
