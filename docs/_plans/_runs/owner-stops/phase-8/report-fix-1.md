## Fix round 1

All 18 findings are fixed. Paths are under `<p8 lane>/plugins/`, and `S/` means `agents-core/skills/`.

1. `S/execute-plan/SKILL.md:359`: `at pr ready` runs from the checkout holding the run state, with `--repo <code checkout>` for a split run. The manual route is the fallback.
2. `agents-core/seed/AGENTS.md:61`, `S/git-discipline/SKILL.md:114`: only `main`, `master`, `develop` and merges ask; `trunk` or `staging` need `at grant rule`. In p1, `origin/HEAD` is not read for the push verdict, only for branch deletion and the lease push.
3. `agents-tasks/skills/complete-task/SKILL.md:131`: added the fallback for no `ship` list or no run state (checklist, `git push -u origin <branch>`, `gh pr create`).
4. `S/execute-plan/SKILL.md:252`: a structural failure blocks the row, asks nothing, and independent work goes on.
5. `S/unattended-run/SKILL.md:62`, `:122`, `:135`: the ceiling setup question is gone and the later questions are renumbered. `At review cap` is now a `Defaults` override, passed as `continue` when absent because the CLI default is `park`.
6. `S/unattended-run/SKILL.md:175`: a recommendation is taken except for an owner-only item.
7. `S/git-discipline/references/autonomy-levels.md:114`: `Autonomy max` caps the level, PR creation included, and grants no push. The same is now said in the seed, `git-discipline`, `repo-scope.md` and `execute-plan`.
8. `agents-tasks/skills/task-ledger/references/repos-and-autonomy.md:75`: "No level authorizes a merge outside `at pr merge`, a release or a deploy" now reads word for word there, and in the seed, `git-discipline`, `repo-scope.md` and `execute-plan`.
9. `S/subagent-protocol/references/agent-loop-recipes.md:34`: removed the "ready-for-review" exclusion.
10. `S/execute-plan/references/review-gates.md:72`, `S/subagent-protocol/references/peer-check.md:95`: `warn` mode sends no notice, so the run reports the failure in its next status.
11. `S/unattended-run/SKILL.md:172`, `peer-check.md:123`, `S/subagent-protocol/SKILL.md:182`: a `[C]` whose acceptance loses data or evidence is the owner's, inside a criterion or not. The cap rule sentence is in `unattended-run`, `execute-plan` step 8 and `subagent-protocol`.
12. `S/execute-plan/SKILL.md:254`: extra rounds now require level `decide` or `full` and a new minimum within the last two.
13. `S/unattended-run/SKILL.md:174`: added `--ttl` for an entry with no `kind`.
14. `S/execute-plan/SKILL.md:362`: `--serve` only when `serve` is declared; otherwise the worker runs the `preview:` command itself.
15. `agents-core/seed/AGENTS.md:73`: added `Run: HANDOFF`.
16. `S/setup-project/references/adopting-updates.md:81`: a bullet beside a stricter local line goes into the question.
17. `agents-tasks/skills/complete-task/SKILL.md:174`: a split run pushes the hub closeout commit separately.
18. `S/subagent-protocol/SKILL.md:268`: now "A fix round past the cap".

**Recheck done:** p3 `run-guard.sh` disagreed with my text. A supervised worker at `decide` gets the task's `Owner only:` line, or without one the default line with its classes. Fixed at `S/unattended-run/SKILL.md:236` and `S/execute-plan/references/run-state.md:169`.

### Commands

| Command | Exit |
|---|---|
| `python3 scripts/build.py --check` (after the last edit) | 0 |
| `python3 scripts/tests/test_task_brief.py` | 0 |
| `python3 scripts/tests/test_codex_compat.py` | 0 |
| `python3 scripts/tests/test_skill_commands.py` | 1 (still only `at ruling` and `at pr ready`) |
| `bash scripts/tests/test-at.sh` (840 passed, 0 failed) | 0 |

`test-at.sh` ran before a final line-wrap edit in the seed, which changed no wording.

`wc -l`: seed 198 of 200. `SKILL.md` files, limit 500: `execute-plan` 406, `subagent-protocol` 297, `unattended-run` 270, `complete-task` 205, `git-discipline` 198, `supervise` 192, `ask` 104, `connectors-and-mcp` 96.

The `block-dangerous-git` hook blocked one of my Bash calls because its script text quoted `at pr merge`. I made that prose edit with the Edit tool instead; no merge command was run.

### Left for the recheck
- **Lanes still in fix rounds:** the `Awaiting merge:` and `Merge pending:` finish rules, the p2 coordinator fence list and the p1 lease push wording.
- **Driver against the cap rule:** `run-state.md` (about line 103) still says the driver parks a phase at its cap as `decide` or `owner-only`. `--at-review-cap continue` also parks on any critical finding. Both describe the code, which is looser than the one-sentence rule.
- **Earlier gaps, unchanged:** doctor misses the old "Default autonomy is L1" line, and the p6 seed allow list has no `at pr ready`.

## Status: DONE_WITH_CONCERNS
## Summary: all 18 review findings fixed in the p8 worktree, uncommitted
## Concerns: `test_skill_commands.py` fails until P4 and P6 land; the driver's parking is looser than the new cap rule
## Files changed: 26 files in `<p8 lane>` (278 insertions, 179 deletions)
## Not checked: `run-all.sh` and `test-hooks.sh` not run; the recheck items above
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-8/report.md
