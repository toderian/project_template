This is the re-review of the final repair of the `owner-stops` change.

Read `docs/_plans/_runs/owner-stops/final/findings-1.md`. It merges every reviewer's findings by site.

The repair is the uncommitted working-tree diff on top of HEAD. See it with:

    git diff HEAD -- . ':(exclude)docs/_plans'

For each row of the "Fix" table, say fixed, partly, or not fixed, with a file:line reference. The paths in that table are under `plugins/agents-core/` unless they start with another directory.

The rows of the "Ruled, not fixed" table are decided. They are not findings.

Admit only two kinds of finding: a regression that the repair introduced, or a "Fix" row that is still unmet. Nothing else counts.

This review is read-only. Do not edit, stage, commit, stash or revert anything.

Reply with the `## Status:` line first, then the rows, the findings (one line each), and end with these two lines:

## Verdict: PASS|FAIL
## Findings: N (C:x I:y M:z)
