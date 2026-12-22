## Status: DONE_WITH_CONCERNS

P8 prose and default changes are in the worktree, uncommitted. `test_skill_commands.py` fails here only because `at ruling` and `at pr ready` belong to other lanes.

## Test plan
| Behaviour | Proof |
|---|---|
| `run-state init` defaults to L3 | one assert added in `scripts/tests/test_task_brief.py` |
| `check_repos_config.sh` default max L3 | none added (constant change) |
| Prose | `test_skill_commands.py`, `test-at.sh` (seed line limit) |

## Per criterion
Paths are under `<p8 lane>/plugins/`; `S` = `agents-core/skills/`.

1. **Push authority:** `agents-core/seed/AGENTS.md`, "Autonomy and git"; `S git-discipline/SKILL.md` (Push discipline, Autonomy ladder, ship checklist); `references/autonomy-levels.md`; `S execute-plan/SKILL.md` step 2 and `references/repo-scope.md`; `agents-loop` table in `S subagent-protocol/references/agent-loop-recipes.md`.
2. **execute-plan:** `SKILL.md` "Run to the end", step 8 (ready, preview, stacked work), steps 5.7-5.8; `context-budget.md`, `run-state.md`; `agents-tasks/skills/complete-task/SKILL.md` step 6a and 8.
3. **unattended-run:** default decision table and the ten owner-only classes in step 5; step 3 question 1; BLOCKED form in step 4 and the supervisor paragraph.
4. **ask:** `at ruling list`, `Findings:` line, `at ruling add`.
5. **setup-project:** new §2a in `references/adopting-updates.md`.
6. **Limits and names:** all under 500 lines, skills named by full id.

Also done: `preview:` slot in the seed; `auto_gates`, no-verdict reasons and the cap-plus-two ceiling (`subagent-protocol`, `peer-check.md`, `scripted-driver.md`, `review-gates.md`); four command lines in `README.md`; L3 defaults in `task_brief.py`, `check_repos_config.sh`, `repos.project.md`, `repos-and-autonomy.md`.

## Old rules removed
"A push needs both"; seed "Default autonomy is L1 ... no pushes"; L3 as draft only and the "mark ready for review" exclusion; `autonomy: L1` defaults; free-form `Run: BLOCKED owner:`; `Run: BLOCKED context budget` (now `Run: HANDOFF`); "Two rounds is the whole loop"; "Do not push" in adoption; "Force push is always refused" (now excepts P1's proven lease).

## Line counts
git-discipline 192, unattended-run 274, execute-plan 396, ask 100, subagent-protocol 295, complete-task 202. Seed 198 (limit 200).

## Checks
| Check | Result |
|---|---|
| `python3 scripts/build.py --check` | 0, nothing rewritten |
| `python3 scripts/tests/test_skill_commands.py` | **1**: only `at ruling` (ask) and `at pr ready` (6 files) unknown; rerun after P4 and P6 merge |
| `python3 scripts/tests/test_task_brief.py` | 0 (31 tests) |
| `python3 scripts/tests/test_codex_compat.py` | 0 |
| `bash scripts/tests/test-at.sh` | 0, 840 passed. First run failed on a 201-line migrated `AGENTS.md`; I trimmed the seed |

`git diff --stat`: 22 files, +219/−155, all inside the fence.

## Changes needed outside the fence
- `agents-core/lib/task_run.py:1135`: `work_mode="same-branch", autonomy="L1")` to `autonomy="L3")`.
- `agents-core/lib/run_watch.py:69` and `lib/at.py:2049,2054`: replace `Run: BLOCKED <decision>` with the `owner-only: <item> | reply:` form.
- `S connectors-and-mcp/SKILL.md:42`: L3 row still says draft PR and stop before ready-for-review.
- `agents-tasks/skills/supervise/SKILL.md:31`: the token budget line lacks `| reply:` (check `sup_watch.py:851` too).

## Gaps for lane details
- P6: allowed `--class` values for `at ruling`, and where rulings are stored.
- P7: whether `at lease take` runs a service's `serve` itself. I wrote "take the lease, run its command".
- P5: exit code or message for a no-verdict reply.
- P3: whether `<item>: <detail>` is accepted for default classes, and which classes pass at supervisor level `full`.

## Guesses to confirm
- A repo's `Autonomy max` only caps what a task row may request; it no longer stops an allowed push. Older seeded `L1` rows therefore do not block.
- At `full`, only `data-loss:` passes (old text kept). At `strict`, the same BLOCKED form applies, and I dropped "A supervised worker gets no strict check here".
- An acceptance `[C]` at the cap now stops as `owner-only: acceptance: ...`, because `review cap` is refused at `decide`.
- The one-line glosses of the ten classes are mine.
- Step 3 of unattended-run now recommends `continue` at the ceiling instead of `park`.

## Not checked
`test-hooks.sh` (no test it reads changed), `run-all.sh`, and no command from other lanes was run. Prose about their behaviour rests on the plan's table and phase boxes.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-8/report.md
