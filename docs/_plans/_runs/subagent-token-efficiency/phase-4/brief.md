# Brief: phase 4 (P4)

Plan: docs/_plans/subagent-token-efficiency.md. Work only in your lane worktree; commit nothing (the coordinator commits). Never `git commit -a`, never push.

## Phase P4 — Drift against the active install record

Shape: `lib/at.py` at most +35 lines, one test in `scripts/tests/test-at.sh` or a Python test with a fixture
`installed_plugins.json`.

- Read `~/.claude/plugins/installed_plugins.json` (`CLAUDE_CONFIG_DIR` honoured as the cache lookup does);
  compare the user record and this checkout's project record for `agents-core@agents-template` with the
  marketplace version; one WARN line each, naming `at update` or the re-pin. Missing or unreadable file: no
  warning.

## Done when

- `at doctor --drift` warns when the active user record, or a project record whose `projectPath` is this checkout, in `~/.claude/plugins/installed_plugins.json` is below the marketplace version; test covers both and a missing file.

## Scope fence

Edit only:
- plugins/agents-core/lib/at.py
- scripts/tests/ (exactly one new test)

Anything else: stop and report NEEDS_CONTEXT.

## Checks

Run in the lane worktree: `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh`.

## Report contract

Reply with:
- `## Status: DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED`
- files changed
- checks run, each with command, exit status and result
