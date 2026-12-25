# Report: context-growth phase 4, coordinator budget 170,000

## Test plan

| Behaviour | Layer | Test |
|---|---|---|
| armed Claude coordinator under budget at 169,999 | hook (`test-hooks.sh`) | "p4 context: a coordinator at 169,999 starts the phase" |
| same, over at 170,001 | hook | "p4 context: a coordinator at 170,001 is refused" |
| session past the budget still refused (phase start, implementer dispatch), and the other P4 cases still test the limit | hook | existing P4 cases, fixture raised to 180,000 (context 180,010) |
| `git config agents.contextBudget` overrides | unchanged code path | no new test |

Fixtures: `ctx-over.jsonl` (was the 120,000 one), `ctx-169999.jsonl`, `ctx-170001.jsonl`; one line each.

## Test first

Brief's probe, run from the phase worktree root. `test-hooks.sh` has no way to run a subset of cases.

Before the constant changed (test edits and constant were applied after this run):

```
169999
169989 exit=1
170001
169991 exit=1
```

After:

```
169989 exit=0
170001
169991 exit=1
```

## Changes (this phase only)

- `plugins/agents-core/lib/context_doctor.py`: 1 (constant and comment).
- `plugins/agents-core/skills/execute-plan/references/context-budget.md`: 2 figures.
- `plugins/agents-core/skills/execute-plan/SKILL.md`: 1 figure, no added text.
- `scripts/build.py`: 1 (comment).
- `plugins/agents-core/hooks/tests/test-hooks.sh`: 1 comment; 2 case labels; fixture 120000 to 180000; expected 120010 to 180010 (3); `ctx-110.jsonl` renamed `ctx-over.jsonl` (7); 2 boundary cases with their 2 fixtures added.

Obsolete code, tests or fixtures deleted: none.

`git diff --stat 382ae54` on the scope-fence files (includes earlier phases' edits to the same files):

```
 plugins/agents-core/hooks/tests/test-hooks.sh      |  34 +-
 plugins/agents-core/lib/context_doctor.py          |   2 +-
 plugins/agents-core/skills/execute-plan/SKILL.md   | 403 ++++++---------------
 .../execute-plan/references/context-budget.md      |   4 +-
 scripts/build.py                                   |   2 +-
 5 files changed, 136 insertions(+), 309 deletions(-)
```

## Checks

- probe: above, matches the brief.
- `bash -n plugins/agents-core/hooks/tests/test-hooks.sh`: exit 0.
- `python3 scripts/tests/test_codex_compat.py`: 15 tests, OK.
- `python3 scripts/build.py --check`: `build: ok`.
- `wc -m plugins/agents-core/skills/execute-plan/SKILL.md`: 16969 (limit 18000).
- `grep -rnE "110 ?k|110,000|110_000|110000|120000|120010|ctx-110" plugins scripts README.md`: one match, `plugins/agents-core/lib/review_policy.py:182`, the git symlink file mode "120000". Not a budget.

## Deferred checks

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`
- `bash scripts/tests/run-all.sh`
- `bash scripts/tests/test-at.sh`

## Notes

- The 70k to 88k restart figures stay in the skill texts (measured values); the constant's comment uses the plan's reason.
- The 150,000 budget for other runs is unchanged.
- Out of scope, not edited: `README.md` near line 218 says a positive `autoCompactWindow` disables the budget for both clients, omitting the coordinator exception. It states no number.
- Not checked: the new and edited hook cases have not run (`test-hooks.sh` is deferred). A mistake in them would show only there.

## Status: DONE
## Summary: armed Claude coordinator budget is 170,000 in constant, texts and test fixtures
## Files changed: plugins/agents-core/lib/context_doctor.py, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/context-budget.md, scripts/build.py
## Not checked: hook test suite, run-all.sh, test-at.sh (deferred)

## Fix round 1

Full run of `bash plugins/agents-core/hooks/tests/test-hooks.sh` in the phase worktree, before any change: `Summary: 1740 passed, 2 failed.` Failing, both caused by phase 4 (expected `rc=0`, got the refusal at 180010):

- "p4 context: without the coordinator line autoCompactWindow still turns the budget off"
- "p4 context: an armed Codex coordinator keeps the pre-P4 rule (window set: no budget)"

Cause: the P4 cases' working directory was not a git repository, so the hook never read `autoCompactWindow` and applied the 150000 default. The old 120010 fixture sat below it, so both cases passed without testing the window. The hook is correct.

Changes:

- `plugins/agents-core/hooks/tests/test-hooks.sh`: `git init` of the P4 working directory, its `.git` removed at the P4 cleanup line; fixture stays 180000.
- Minor 1: deleted the case "p4 context: a coordinator under 170k starts the phase" (subsumed by the 169,999 case).
- Minor 2: `README.md`, one sentence now names the armed Claude coordinator exception.

After: both cases PASS; Summary: 1741 passed, 0 failed. No other failing case. After that run started, one line of the test file was re-wrapped (comment moved onto the `git init` line); `bash -n` passes on the final file, the suite was not rerun for it.

Still deferred: `bash scripts/tests/run-all.sh`, `bash scripts/tests/test-at.sh`.

## Status: DONE
