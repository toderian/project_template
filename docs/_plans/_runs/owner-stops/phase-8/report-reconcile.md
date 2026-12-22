## Reconcile round

All paths are under `<p8 lane>/`. Line numbers are approximate to within a few lines. `S/` means `plugins/agents-core/skills/`.

### Corrected statements

- `S/unattended-run/SKILL.md:175`: "another round while the count still falls, then follow-ups" is now: another round while a new minimum was reached within the last two and under the ceiling; then `Ruling:`, follow-ups, `at peer cap`, continue. Only a `[C]` inside an acceptance criterion stops.
- `S/subagent-protocol/references/peer-check.md:106`: the at-cap bullet now says the run does not stop, and that `at peer cap` accepts a spent gate, an automatic one included. The acceptance `[C]` stop with `| reply:` was already correct and is unchanged.
- `S/unattended-run/SKILL.md:177`: "taking over from an archived or closed task" is now `take --for`, with `--serve` for a worker; takeover applies to `service` and `host` entries.
- `S/unattended-run/SKILL.md:180`: the item form is now `owner-only: <class>: <what> | reply: <answer>`.
- `S/unattended-run/SKILL.md:236`: "supervised `decide` takes default classes; `review cap` and `new gate` refused" is now: no default classes and no `| reply:`; `review cap` needs the note line; `new gate` is refused at `decide` and `full`.
- `S/execute-plan/SKILL.md:65`: removed the free-form `Run: BLOCKED owner:` mention; `review cap` needs the note line, and `new gate` is accepted only at `strict`.
- `S/execute-plan/references/run-state.md:152`: the typed reasons are rewritten from `grants.py`, including the decide-park send-back and the supervised-worker rules. The free form is gone.
- `S/execute-plan/SKILL.md:22`: added what the coordinator may run, read and write, and that `at pr ready`, `--serve` and `--health` are worker-only. The "armed gate denies `Write` and `Edit`" line now excepts the memory directory.
- `S/execute-plan/SKILL.md:356`: the preview `take` with `--ttl` and `--wait`, then "run its command", is now `at lease take <resource> --for <TASK-ID> --serve`, then `at lease resources --health`.
- `S/execute-plan/SKILL.md:362`: `at pr status --wait` now states the 3600 limit and exit 3 for timeout, closed PR, `gh` failure or no recorded PR.
- `S/execute-plan/references/context-budget.md:78`: new bullet on `service` and `host` entries, `--serve`, `--health` and takeover.
- `S/git-discipline/SKILL.md:50`: "runs the checklist's `bump` command" is now: runs the `ship` list in `.agents/checks.json`; exits 3 without one; a draft step stays draft.
- `S/execute-plan/references/scripted-driver.md:220`: "parked as `decide` until a supervisor extends; a coordinator extends itself" is now: at `decide` or `full` one further round is granted automatically. The example ceiling is 4.
- `S/subagent-protocol/SKILL.md:146`: further rounds are now conditional on level `decide` or `full`.
- `S/subagent-protocol/references/peer-check.md:83`: the auto gate now has its real conditions (base moved, content changed, `decide` or `full`, one dispatch, `auto_gates`, the note line). Two verdictless replies are forgiven per gate. Removed "credits/policy not retried".
- `S/execute-plan/references/review-gates.md`: removed the same "not retried hourly" claim.
- `S/ask/SKILL.md:27` and `:93`: added `.agents/rulings.md`, `list --class`, `--task`, the line form, the class names and the refused stems.
- `S/setup-project/references/adopting-updates.md:70`: now describes what doctor prints, and tells the adopter to read for old autonomy wording that doctor misses.
- `README.md:94`: `at pr status --wait 600` lacked the required `--task` and now has it. Line 93 now names the `ship` list.

### Hunks newly inside the fence

- `plugins/agents-core/lib/task_run.py:1135`: `L3`.
- `S/connectors-and-mcp/SKILL.md:42`: L3 row.
- `plugins/agents-tasks/skills/supervise/SKILL.md:31` and `plugins/agents-core/lib/sup_watch.py:851`: added `| reply: <new budget or stop>`.

### Commands

| Command | Exit |
|---|---|
| `python3 scripts/build.py` | 0 |
| `python3 scripts/build.py --check` (rerun after the last edit) | 0 |
| `python3 scripts/tests/test_task_brief.py` (31 tests) | 0 |
| `python3 scripts/tests/test_codex_compat.py` (10 tests) | 0 |
| `python3 scripts/tests/test_task_run.py` (88 tests) | 0 |
| `python3 scripts/tests/test_sup_watch.py` | 0 |
| `python3 scripts/tests/test_skill_commands.py` | 1 |

`test_skill_commands.py` names only two commands:
- **`at ruling` (not a verb):** `ask/SKILL.md`. P6 should land it.
- **`at pr ready` (not a subcommand):** `execute-plan/SKILL.md`, `repo-scope.md`, `git-discipline/SKILL.md`, `autonomy-levels.md`, `agent-loop-recipes.md`, `complete-task/SKILL.md`. P4 should land it.

Line counts: the seed is 198 of 200. The largest changed `SKILL.md` is `execute-plan` at 400 of 500. `git diff --stat` shows 26 files, 257 insertions and 170 deletions.

### Not verified against code

- `ask/SKILL.md` says to commit `.agents/rulings.md` with the work. I found no code that requires or forbids this.
- "An owner-started run reads `decide`" comes from the plan; I did not check the default in `grants.level`.
- P3 is still in a fix round, so recheck `run-state.md` and `unattended-run` if its supervised-worker branch changes.

### For the coordinator

- **Doctor gap (P6):** its patterns do not match the old seed line "Default autonomy is **L1** ... no pushes".
- **Seed settings (P6):** the allow list has `at pr merge`, `stack` and `status`, but I saw no `at pr ready`. A worker may be prompted for it.
- **P3 comment:** the `run-guard.sh` header suggests a supervised worker at `decide` gets the full item list, but the code gives it no default classes. I followed the code.
- **File name:** the ship list is read from `.agents/checks.json`, not `check.json` as your message had it.

## Status: DONE_WITH_CONCERNS
## Summary: P8 prose now matches the lane code, and the four extra hunks are applied.
## Concerns: `test_skill_commands.py` fails until P4 and P6 land; the doctor and allow-list gaps above.
## Files changed: 26 files in the p8 worktree, uncommitted
## Not checked: `run-all.sh` and `test-hooks.sh` were not run. `test-at.sh` was not rerun, as the seed did not change this round. The three items under "Not verified" remain.
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-8/report.md
