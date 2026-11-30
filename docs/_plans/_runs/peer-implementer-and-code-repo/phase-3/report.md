## Test plan

| Behaviour | Layer | Test (scripts/tests/test-at.sh, section "at doctor: a plugin cache behind the marketplace") |
|---|---|---|
| No `known_marketplaces.json`: no line, exit 0 | CLI integration, fake HOME | "no known_marketplaces.json: --drift is silent and exits 0" |
| Equal versions print nothing. Newest cache is picked numerically: cache dirs `1.9.0` and `1.14.0`, marketplace `1.14.0`, so a string sort would wrongly report `1.9.0` as behind | same | "equal versions print nothing (1.14.0 is newer than 1.9.0, compared numerically)" |
| Cache 1.14.0, marketplace 1.19.5: `--drift` names both versions and `at update` | same | "--drift names both versions and at update" |
| `at doctor` reports it as WARN | same | "at doctor reports a stale cache as WARN" |

Fixtures are built inline: 2 empty cache dirs, a one-line `known_marketplaces.json` and a one-line `plugin.json`. There are no fixture files.

Checks run:
- `bash scripts/tests/test-at.sh`: **571 passed, 0 failed** (49 s).
- `plugins/agents-core/bin/at doctor --drift` with my real HOME, both inside the repo and in /tmp, printed `agents-template: installed plugins are behind the marketplace (claude cache 1.14.0 < 1.19.5; codex cache 1.16.0 < 1.19.5); run \`at update\`.` and exited 0. This matches the reported defect.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: **429 passed, 5 failed**. See the concerns below.

## Status: DONE_WITH_CONCERNS

Implementation:
- `installed_behind(home)` was added to at.py. It reuses `cached_plugins_for_harness`, `_version_key` and `MARKETPLACE`. It only reads files and starts no subprocess. On `OSError`, `ValueError`, `KeyError` or `TypeError` it returns None.
- `cmd_doctor_drift` prints the stale-cache line first, before the git-repo check. A stale cache is a machine-level problem, so the line also prints outside a git repo.
- `cmd_doctor` appends the same line as a WARN finding.

Files changed:
- /home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/at.py: +31 / -1. The limit was 35.
- /home/vi/work/vitalii/repos/project_template/scripts/tests/test-at.sh: +16. The limit was 20.

## Concerns
1. **test-hooks.sh now fails on this machine (5 cases), and it is outside my scope fence.**
   - Failing file: `plugins/agents-core/hooks/tests/test-hooks.sh`, the `drift_case` cases under "session-drift.sh" (~line 1326).
   - Cause: the hook test runs with the real HOME. The real HOME has stale caches, so every drift case gets the extra line.
   - The failing cases are the ones expecting silence and the ones expecting exactly 1 line: "matches the seed is silent", "one missing routing row", "missing ask rules", "never seeded is silent" and "outside a git repository is silent".
   - CI has no cache, so it would pass there. The pre-commit `run-all.sh` will fail locally.
   - Suggested fix: run the hook under a fake empty HOME inside `drift_case`. For example, add `HOME="${WORKDIR}/drift-home"` in front of both `"${BASH_BIN}" "${DRIFT_HOOK}"` calls.
   - Optionally, add one case where a fake HOME with a stale cache gets the line.
2. **The hook now prints the stale line outside a git repo.** This is a design choice: the problem belongs to the machine, not the repo. If silence outside a repo matters more, move the print after the `rev-parse` check.

## Status: DONE_WITH_CONCERNS
## Summary: `at doctor --drift` and `at doctor` now report when a Claude or Codex agents-core cache is older than the agents-template marketplace, and tell the owner to run `at update`.
## Concerns: test-hooks.sh session-drift cases read the real HOME, so 5 fail on this machine. That file is outside the fence; fix it by setting a fake HOME in `drift_case`. The line also prints outside a git repo, by design.
## Files changed: plugins/agents-core/lib/at.py, scripts/tests/test-at.sh
## Not checked: run-all.sh (the brief said not to run it); behaviour when `installLocation` is a relative path (it would be resolved against the cwd, so a wrong path gives no line)

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-3/report.md