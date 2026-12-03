# Task: add a `--json` flag to scripts/check-addon-pins.sh

You are the implementer for one small task in this repository. Read `AGENTS.md` first and follow it.

## Goal
`scripts/check-addon-pins.sh --json` prints exactly one JSON object on stdout instead of the text lines:

```json
{"addons": [{"name": "...", "package": "...", "pinned": "1.2.3", "latest": "1.2.4", "status": "stale"}], "stale": true}
```

- `status` is `ok` (latest equals pinned), `stale` (npm has another version) or `skip` (npm did not answer; `latest` is `null`).
- `stale` is true when any add-on is stale.
- When npm is not installed: `{"addons": [], "stale": false, "skipped": "npm is not installed"}`.
- Exit codes are unchanged: 1 when a pin is behind, else 0. Without `--json` the text output is byte-for-byte unchanged.
- An unknown argument prints a usage line to stderr and exits 2.
- Build the JSON with python3 (stdlib) or jq; no new dependencies.

## File fence
You may change only:
- `scripts/check-addon-pins.sh`
- a new test `scripts/tests/test-check-addon-pins.sh` (use a fake `npm` on `PATH`; no network)
- `CHANGELOG.md` (one line under the unreleased section, if there is one)

Do not touch any other file. Do not edit generated files.

## Checks
- `bash scripts/tests/test-check-addon-pins.sh`
- `python3 scripts/build.py --check`
Do not run `scripts/tests/run-all.sh` (it needs tools this sandbox lacks).

## Done
All checks pass, then one commit in the format AGENTS.md gives (`type: summary`, then `What changed:` / `Why:` / `Checks:`). Do not push. Reply with a short report: files changed, checks run with results, anything left open.
