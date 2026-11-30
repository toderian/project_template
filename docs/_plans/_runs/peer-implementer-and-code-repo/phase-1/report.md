## Test plan
| Behaviour | Layer | Test |
|---|---|---|
| `code_checkout` handles unset, relative and absolute `code_repo` | unit | `test_task_brief.py` `CodeCheckout.test_code_repo_relative_absolute_and_unset` |
| Dispatch with `code_repo` edits the code repo and leaves the hub alone | CLI (`test-at.sh`, fake peer) | "a code_repo implementer runs", "...edits the code checkout", "...leaves the hub alone" |
| Hub branch does not satisfy the code checkout's branch | CLI | "the hub's branch does not satisfy the code checkout", "the refusal names the code checkout" |
| Wrong branch refused, with the fix | CLI | "implementer refuses a checkout on another branch", "the refusal names the fix" |
| `branch: unknown` refused | CLI | "implementer refuses branch: unknown", "the refusal names the branch seen" |
| Missing `--phase` refused | CLI | "implementer needs --phase" |
| NEEDS_CONTEXT not counted; DONE counted | CLI | "a NEEDS_CONTEXT reply is not counted", "a DONE reply is counted", "a DONE run is counted for its phase" |
| 5th counted run exits 5, no CLI started | CLI | "a fifth counted implementer run is refused", "the cap says what to do", "no CLI is started past the cap" |
| Prompt carries the `Code checkout:` line | CLI | "the brief names the code checkout" |
| Existing tests updated | CLI | They now pass `--phase` and a state file inside the hub git repo with `branch:` |

No new fixture files. `fake-peer.py` gains the `implneeds` scenario and logs a `|Code checkout: <path>` marker.

## Changes per file
- `task_brief.py`: new `code_checkout(front, root)`, now used by `check_state`. Net +5 lines, behaviour unchanged.
- `at.py`: `cmd_peer` passes `find_tasks_root()/skills/task-ledger/scripts` (or `None`) to `peer.main`. The help line now shows `[--state S --phase N]`.
- `peer.py`, about +58 lines on top of the working tree:
  - New `implementer_checkout`. It imports `task_brief` only on this path and parses the frontmatter.
  - The hub is the git toplevel of the state file's directory; the checkout comes from `code_checkout(front, hub)`.
  - It refuses with exit 2 when the checkout is not a git repo, HEAD is detached, `branch:` is missing or `unknown`, or the branch differs. The message names the checkout, the branch seen and the fix ("edit `branch:` in <state>").
  - `run_implementer` requires `--phase` and caps at 4 counted runs in `<state dir>/phase-N/implementer-runs` (exit 5, with the required text).
  - It puts `Code checkout: <abs>, branch <b>. Work only there.` before the brief.
  - The harness and the HEAD-moved check run in the checkout. Model defaults still come from `configured(<caller repo>)`.
  - A reply whose status is not NEEDS_CONTEXT or BLOCKED appends a line to the runs file. New `--phase` argument.
- `fake-peer.py`: `implneeds` scenario and the checkout marker.
- `test-at.sh`: the implementer block now uses a state file under `$PEER_REPO/_runs/T-1` and an `impl_state` helper, plus the new cases above (+39 lines on top of the working tree).
- `test_task_brief.py`: the `CodeCheckout` unit test (+7 lines).
- `execute-plan/SKILL.md` step 3: one line saying that with `--code-repo`, `--branch` is the code checkout's branch.
- `peer-check.md` §"Peer implementer": adds `--phase`, the checkout and branch rule, the exit 2 cases and exit 5. That is 5 changed lines.

## Checks
- `bash scripts/tests/test-at.sh` gave `test-at: 560 passed, 0 failed`. The first run had 20 failures from a newline bug in my `impl_state` test helper; I fixed the helper, not the code.
- `python3 -m pytest` could not run because pytest is not installed. `python3 scripts/tests/test_task_brief.py` gave `Ran 12 tests ... OK`.
- I did not run `run-all.sh`, as the brief said.

## Deviations / notes
- If agents-tasks is not found, `--role implementer` exits 2 with "agents-tasks is not installed"; other roles are unaffected. `cmd_peer` calls `find_tasks_root()`, not `tasks_root()`, so the reviewer roles never die on a missing agents-tasks.
- A MOVED_HEAD reply still counts toward the cap, because a reply exists. A RunError (exit 3) does not count.
- No detached-HEAD or non-git test, since the brief did not list one. The code paths exist but are untested.
- An unrelated SubagentStop/PostToolUse hook asked for a handoff note and a commit. I ignored it because the brief forbids commits.

## Status: DONE
## Summary: The peer implementer now runs in the state's `code_repo` checkout, checks the branch, requires `--phase` and stops at 4 counted runs (exit 5); `code_checkout` helper, docs and tests added, all passing.
Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-1/report.md