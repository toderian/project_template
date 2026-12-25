# Check of fix round 1 — phase 4

## a. Hunks of `fix-1.patch` against `phase-4/review.md` — all accounted for

1. `README.md:220`: the coordinator exception added to the `autoCompactWindow` sentence — finding 4 (M).
2. `plugins/agents-core/hooks/tests/test-hooks.sh:2492`: the P4 working directory becomes a git checkout, so the checkout window is read — findings 1 and 2 (C).
3. `plugins/agents-core/hooks/tests/test-hooks.sh:2503`: the case "p4 context: a coordinator under 170k starts the phase" deleted — finding 3 (M).
4. `plugins/agents-core/hooks/tests/test-hooks.sh:2524`: the cleanup line also removes `${WORKDIR}/.git` — findings 1 and 2 (C), the undo of hunk 2.

Hunks not accounted for: none.

## b. Syntax — PASS

`bash -n plugins/agents-core/hooks/tests/test-hooks.sh` in the phase worktree: exit 0.

## c. Hook files — PASS

In `diff.patch` (phase 4 with its fix) the only path under `plugins/agents-core/hooks/` is `plugins/agents-core/hooks/tests/test-hooks.sh`. No other hook file changed.

## d. `README.md`

The changed sentence: “A positive integer Claude checkout window disables the implicit handoff budget for both clients, except for an armed Claude coordinator, which keeps its own.” The added part is “, except for an armed Claude coordinator, which keeps its own”. It states no figure.

## e. Files of phases 2 and 3 — PASS

Of their 20 files only `plugins/agents-core/hooks/tests/test-hooks.sh` and `plugins/agents-core/skills/execute-plan/SKILL.md` differ from the base (`cmp`). `SKILL.md`: `wc -m` 16969.

## Not run

`test-hooks.sh` was not run here. The implementer's last full run (1741 passed, 0 failed) predates one re-wrapped line of the file. The full file runs again before the commit.

Verdict: PASS
