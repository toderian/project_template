# Report: context-growth phase 6, changelog and README

## Test plan

| Behaviour | Layer | Test |
|---|---|---|
| `CHANGELOG.md` holds the five changes under Unreleased | prose | none; claims checked against code and earlier reports |
| `README.md` lists `at context` | prose | none; `build.py --check`, `test_codex_compat.py` (full skill ids) |

Fixtures: none.

## Changes

- `CHANGELOG.md`: five entries after the two existing Unreleased entries (+19 lines). No dated heading needed.
- `README.md`: one `at context` line after the `at doctor` lines (+1). The one-line change from phase 4 is unchanged.

Deleted: nothing.

## Differences from the plan and brief

- The reply cap text says "a `SubagentStop` reply" and does not claim anything for Codex: without an agent id the reply passes.
- The size check covers this marketplace only; the entry says so.
- The worktree does not hold phase 1: `at context` was described from the phase 1 report and the main checkout's code, and does not run here.

## Checks

- `python3 scripts/build.py --check`: `build: ok`.
- `python3 scripts/tests/test_codex_compat.py`: 15 tests, OK.
- `git diff --check`: clean.
- `git diff --numstat` (README count includes phase 4): `CHANGELOG.md` 19 / 0, `README.md` 2 / 1.

## Deferred checks

- `bash scripts/tests/run-all.sh`

## Status: DONE
## Summary: five Unreleased changelog entries and one README line for `at context`
## Files changed: CHANGELOG.md, README.md
## Not checked: `run-all.sh`; `at context` not run in this worktree

## Fix round 1

Both findings of `review.md` fixed, `CHANGELOG.md` only.

1. Before: "Dispatch-first sessions had no such cap before; in other sessions nothing changes."
   After: the same sentence, followed by "A reply with no agent id, or one that cannot be saved, passes whole."
   Checked against `plugins/agents-core/hooks/require-subagent-status.sh` (`save_reply`, `cap_check`).
2. Before: "**`agents-core:execute-plan` survives a compaction whole.**"
   After: "**`agents-core:execute-plan` fits the per-skill re-attach limit, so a compaction no longer cuts it.**"

Checks: `python3 scripts/build.py --check`: `build: ok`; `git diff --check -- CHANGELOG.md`: clean.
