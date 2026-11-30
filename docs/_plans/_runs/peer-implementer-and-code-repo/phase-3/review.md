## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] plugins/agents-core/hooks/session-drift.sh:2-8 — the header comment is out of date. It says the hook speaks only when "this repo has fallen behind the plugin seed". It also says it prints nothing for a repo that is current, never seeded or "not a git repo". Now a stale cache prints a line in all of those cases. The file is outside the fence, so fix the comment in phase 4 (rules).
2. [M] plugins/agents-core/hooks/hooks.json:22 — the hook runs `${CLAUDE_PLUGIN_ROOT}/hooks/session-drift.sh` and that plugin's `bin/at`, which is the cached copy. In the reported case (cache 1.14.0), sessions run the old 1.14.0 `at.py`, and that version has no `installed_behind`. So the session-start line stays silent until the owner runs one `at update` by hand. It only reports staleness that happens after that. This contradicts the plan's Phase 3 claim "The hook runs the marketplace's own `bin/at`". State this limit in the phase 4 CHANGELOG and release note.
## Evidence
- Checklist 1: at.py:957-979 `installed_behind(home)`. It reads `known_marketplaces.json`, then `[MARKETPLACE]["installLocation"]`, then the version in the agents-core `plugin.json`. It loops over claude and codex and reuses `cached_plugins_for_harness` (at.py:168, sorted by `_version_key`) and `_version_key` (at.py:142, numeric tuple). The message matches the brief. It returns None when versions are equal, the cache is newer, the entry is missing, the cache is missing, or it hits `OSError`, `ValueError` (covers `JSONDecodeError` and `UnicodeDecodeError`), `KeyError` or `TypeError` (list or str JSON, null location). Met.
- Checklist 2: `cmd_doctor_drift` prints the line first and still returns 0 on every path. It only reads files and starts no subprocess. Met.
- Checklist 3: `cmd_doctor` appends `("WARN", stale)`. `_print_doctor_findings` (at.py:904) returns 1 only on ERROR, so the exit code does not change. Met.
- Checklist 4: test-at.sh:948-962 builds a fake HOME and covers all four cases. Met.
- Tests fail without the change: the "names both versions" and "WARN" asserts need the new code. The numeric case catches a plain string sort, which would pick 1.9.0 as newest and print the line. The missing-file case catches a missing `try`, which would print a traceback and break `assert_eq "$OUT$RC" "0"`.
- Failure paths: the line runs from `session-drift.sh`, which sends stderr to `/dev/null` and always exits 0. `installed_behind` never raises on bad input.
- Printing outside a git repo: accepted. A stale cache is a problem of the machine, not the repo.
- Shape: at.py +31/-1 against a cap of 35; tests +16 against 20; test-hooks.sh changed 2 lines in place. Within the caps. The fence change is recorded in state.md:41.
- test-hooks.sh: `drift_case` now sets `HOME=${WORKDIR}/drift-home` on both calls. That directory does not exist, so the function returns None and the existing cases stay as they were.
- Runs: test-at.sh 571 passed, 0 failed. test-hooks.sh 434 passed, 0 failed, on this machine whose real cache is stale.
- Simplicity: both callers repeat a 2-line `stale = ...; if stale:` pattern, which is fine at that size. There is no new state, flag or retry. Reuse is as the brief asked.
- Consequences 1: no existing signature changed. The two callers of the new function are both in the diff.
- Consequences 2: `cached_plugins_for_harness` returns {} when the cache is missing. `_version_key` returns (0,) for a name without digits. A non-numeric `version` string is then always "older", which is harmless.
- Consequences 3: the new path only prints to stdout. It writes nothing, persists nothing and logs nothing.
- Consequences 4: a relative `installLocation` resolves against the cwd. It is either silent or reads the wrong file. Rare, and listed in the report.
- Consequences 5: nothing is logged or persisted on failure. The function returns None.
- Consequences 6: a string version sort fails the numeric case. A function without the guard fails the missing-file case. Dropping the WARN append fails the doctor case.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-3/review.md