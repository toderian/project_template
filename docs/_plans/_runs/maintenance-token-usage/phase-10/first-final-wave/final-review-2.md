# Unanchored whole-range re-review

## Status: DONE
## Verdict: FAIL

Required-peer final run-state validation and archive evidence still recompute the raw working-tree coverage. They can accept stale evidence for a changed private-index package or reject a valid approval on converted content. Public task status correctly reports final unknown for the former case. The first consumer can nevertheless exit zero. The open paths are `plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py` (final review checks around line 332) and `plugins/agents-core/lib/task_report.py` (archive evidence around line 437) on tree `5331920a092818618d0a492cf6475a9210913e56`.

Reproduce each direction in a new disposable `ScriptedProviders` fixture from `scripts/tests/test_task_provider_profile.py`. Call `setUp()`, require the peer with `fixture.git('config', 'agents.peerRequired', 'true')`, and run phase 1 through `fixture.invoke('--phase', '1')`. Change `Salut` to `Bonjour` in the fixture’s `locales/fr.json`. Set local `filter.content.clean` to `sed 's/Bonjour/Bonsoir/'`. Add the exact line `locales/fr.json filter=content` to `.git/info/attributes` at the point described below. Call `doCleanups()` on each fixture.

1. Approve with `fixture.invoke()`, then add the attribute. The approved bytes say Bonjour and the package now says Bonsoir. `fixture.cli('task', 'run-state', 'check', 'TST-003', '--final')` wrongly exits 0 while task status reports final unknown.
2. On another fixture, install the attribute before final approval. The valid reviewed package says Bonsoir. The same run-state command wrongly exits 1 with missing peer evidence.

The original l10n restore/handoff mismatch was fixed. Missing historical Git objects after clone or pruning stay unknown. The synthetic study does not measure real token or billing savings. No fixture contents or provider logs were retained for this reproduction.
