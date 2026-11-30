## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] plugins/agents-core/lib/peer.py:291 — the non-git check runs `git rev-parse --git-dir` from inside the checkout. A `code_repo:` that points at a plain subdirectory of a git repo, such as `code_repo: sub` under the hub, passes the check. The harness then runs in that subdirectory on the parent repo's branch. `check_state` instead tests `(code/".git").exists()`, so the two checks disagree on this input.
2. [M] plugins/agents-core/lib/peer.py:291-294 — the detached-HEAD and not-a-git-repo refusals do not name a branch seen, because there is none. They do name the checkout and the fix, which meets the spec as far as it can apply here.
3. [M] scripts/tests/test-at.sh:1143-1222 — no test covers the detached-HEAD or non-git refusals, and none covers HEAD-moved inside a `code_repo` checkout. The brief's test list does not ask for these, and the implementer report states the gap.
## Evidence
- `code_checkout` is at task_brief.py:225-228 and `check_state` uses it at :277. The `code_repo` warning text is unchanged. Net change is +5 lines (+7/−2), within the ≤ +5 Shape.
- In at.py, `cmd_peer` passes `find_tasks_root()/skills/task-ledger/scripts` or `None`. peer.py imports `task_brief` only inside `implementer_checkout`, so the review roles cannot fail on a missing agents-tasks. The help line now shows `[--state S --phase N]`.
- Checkout and HEAD: `implementer_checkout` takes the hub as the git toplevel of the state file's directory and calls `code_checkout(front, hub)`. `run_implementer` sets `repo = checkout` before it builds the Harness and calls `head_sha`, so the harness and the HEAD-moved check run in the checkout. Model and effort defaults come from `implementer_peer(args, repo)`, which reads the caller's `configured`.
- Refusals: all four cases exit 2, each with the checkout path and "fix: edit `branch:` in <state>". The wrong-branch and `unknown` messages name the branch seen, and a missing `branch:` reads `(missing)`.
- Phase and cap:
  - A missing `--phase` exits 2.
  - The runs file is `<state dir>/phase-N/implementer-runs`.
  - The run is refused when `done >= 4`, with exit 5 (`CAPPED`) and the exact required text.
  - A line is added only when the status is not in `UNCOUNTED` = (NEEDS_CONTEXT, BLOCKED).
- The prompt line `Code checkout: {checkout}, branch {branch}. Work only there.` comes before the brief, and test-at.sh asserts it through the fixture's `|Code checkout:` marker.
- execute-plan/SKILL.md:176 gains exactly one line: "With `--code-repo`, `--branch` is the code checkout's branch." The other edits to step 3 and step 4 belong to the pre-plan change, which is in scope.
- peer-check.md §"Peer implementer" adds `--phase <N>`, the code-checkout and `branch:` sentence, the extra exit-2 cases and exit 5. That is about 5 changed lines on top of the pre-plan section, and the bullet style is kept.
- Tests that cover the required behaviour:
  - A `code_repo` dispatch edits `impl-code/impl.txt` and leaves the hub without it.
  - The hub's branch refuses the code checkout, as do `branch: other` and `branch: unknown`.
  - Running without `--phase` exits 2.
  - After 3 lines plus a NEEDS_CONTEXT run the count stays at 3. A DONE run makes it 4, and the 5th run exits 5 with no calls file.
  - The existing implementer tests were updated to pass `--phase` and use a state file in the hub with `branch:`.
  - The unit test `CodeCheckout` covers unset, relative and absolute `code_repo`.
- Test-plan traceability: every new test maps to a row of the report's Test plan, and I found no redundant test.
- Test runs: `bash scripts/tests/test-at.sh` gave `test-at: 560 passed, 0 failed`. `python3 scripts/tests/test_task_brief.py` gave `Ran 12 tests ... OK`.
- Shape: I cannot separate the peer.py lines added in phase 1 from the +147 total, because no snapshot of the pre-plan file exists. Counting the phase-1 hunks gives roughly 55-60 lines: `implementer_checkout` (~23), the phase, cap and count blocks (~14), the constants and `--phase` argument (~4), and the signature changes. That fits the +60 Shape. Test lines added are about +39 in test-at.sh and +7 in test_task_brief.py, within the brief's +60.
- Scope fence: the edits outside the phase-1 files (seed/AGENTS.md, run-state.md, subagent-protocol/SKILL.md) belong to the pre-plan change, which the brief puts in scope.
Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-1/review-spec.md