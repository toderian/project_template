## Test plan

| Behaviour | Layer | Test |
|---|---|---|
| Brief adds a `## Code checkout` section (absolute path, branch, "Work only there; do not commit, switch branches or stash.") before `## Orchestrator notes` when state.md sets `code_repo` | CLI (`task_brief.py brief --out -`) | `test_task_brief.py::Brief::test_brief_names_the_code_checkout_only_when_the_state_sets_code_repo` |
| The section is left out when there is no state file, or when the state has no `code_repo` | CLI | same test (two `assertNotIn` checks) |
| `at task run` on a resumed run whose `code_repo` is another repository exits 2 with the required text. No harness runs (no `.calls` file), and state.md stays byte-identical | `at task run` with the `--driver-cmd` fake harness | `test_task_run.py::TaskRun::test_a_resumed_run_with_a_foreign_code_repo_exits_2_before_any_dispatch` |
| `code_repo: .` (the hub itself) is not refused | `at task run --dry-run` | same test, last line. This guards against refusing too much. |

No new fixtures. Both tests build their state with `run-state init`.

Checks run:
- `python3 scripts/tests/test_task_brief.py`: 13 tests, OK.
- `python3 -m unittest scripts/tests/test_task_run.py -k foreign -k dirty_tree -k resume`: 5 tests, OK.
- `python3 scripts/tests/test_task_run.py`: 64 tests, OK (93.7 s, under the 2-minute limit).
- `run-all.sh` not run, as the brief says.

## Implementation notes

- `task_brief.py` had no frontmatter reader of its own. `check_state` parses frontmatter inline, mixed with its error reporting. I added `state_front(path) -> dict` (7 lines), which returns `{}` when the file is missing or has no frontmatter.
- `render_brief` uses `state_front` plus the existing `code_checkout(...).resolve()`. If `branch:` is missing, the section shows `unknown`.
- `preflight` in `task_run.py` reuses `task_brief.state_front` and `code_checkout`. It refuses when the resolved checkout differs from `repo.resolve()`.
- The refusal goes into the existing `problems` list, so it prints as `at task run: TST-003: at task run does not support code_repo yet; run agents-core:execute-plan, with `implementer:` for a peer implementer` and exits 2. `open_state` is never reached.

## Status: DONE
## Summary: Briefs now name the code checkout and branch when state.md sets `code_repo`. `at task run` exits 2 before any dispatch when a resumed run's `code_repo` is another repository.
## Concerns:
- The check compares resolved paths, not git toplevels. A `code_repo` set to a subdirectory of the hub counts as foreign and is refused. That fails safe and I consider it a rare case.
- The refusal message has the task id after the `at task run:` prefix, which is the existing preflight format.
- `peer.py` has its own copy of `state_front` that takes text instead of a path. I left it alone because it is outside the scope fence.
## Files changed:
- /home/vi/work/vitalii/repos/project_template/plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py (+13; cap was 15)
- /home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/task_run.py (+4; cap was 10)
- /home/vi/work/vitalii/repos/project_template/scripts/tests/test_task_brief.py (+9)
- /home/vi/work/vitalii/repos/project_template/scripts/tests/test_task_run.py (+9; tests +18 in total, cap was 30)
## Not checked: I did not run `run-all.sh` (excluded by the brief). The pre-existing change to `docs/_plans/_runs/peer-implementer-and-code-repo/state.md` is not mine and I did not touch it.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-2/report.md