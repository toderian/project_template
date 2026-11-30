## Status: DONE
## Verdict: PASS
## Findings: 1 (C:0 I:0 M:1)
1. [M] plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py:236 — `reuse`: this adds a second `state_front` parser. `plugins/agents-core/lib/peer.py:252` already has one, and the two differ. Peer's version takes text and returns `None` when there is no frontmatter. Its `"\n---"` substring match also accepts a line that only starts with `---`, such as `---x`; the new one needs an exact `---` line. The Phase 1 ruling settled on "one state_front() parser". peer.py already imports `task_brief` (line 288), so a later phase can switch it to `task_brief.state_front` and drop its own copy. peer.py is outside this phase's scope fence, so this does not block.

## Evidence
- Checklist 1, brief section: done at task_brief.py:162-166. The section sits right after Spec refs and directly before `## Orchestrator notes`. It shows the absolute path through `code_checkout(...).resolve()`, the `branch:` value and the exact required sentence. There is no section when the state file is missing or has no `code_repo`, because `state_front` returns `{}` and the truthiness guard skips it. `check_state` mixes parsing with error reporting, so a separate small helper is justified.
- Checklist 2, refusal: done at task_run.py:1182-1185. The check is inside `preflight`. `main` calls `preflight` at line 1134 and returns 2 before `run_chain`, so `open_state` and the lanes path are never reached. Paths are compared after `resolve()`, so `code_repo: .` is not refused. The text matches the brief, with the existing `at task run: TID:` prefix.
- Checklist 3, tests: test_task_brief.py:36-44 asserts the section is absent with no state file and absent with a state but no `code_repo`. It then asserts the path, branch, sentence and position. Without the change the `assertIn` fails. test_task_run.py:89-97 asserts exit 2, the message, no `.calls` file and a byte-identical state.md. It also runs a `--dry-run` with `code_repo: .` to guard against refusing too much. Without the change the fake harness runs and the `.calls` file exists, so the test fails.
- Shape: task_brief +13 (cap 15), task_run +4 (cap 10), tests +18 (cap 30). size.md flags nothing.
- I ran `python3 scripts/tests/test_task_brief.py`: 13 tests, OK.
- State the diff adds: none. No flags, locks or retries; nothing is persisted on the refusal path.
- Consequences 1: n/a, no signature, return value or error changed. `preflight` keeps the same contract.
- Consequences 2: `code_checkout` returns `root` when `code_repo` is empty and handles absolute and relative paths. `state_front` returns `{}` for a missing file or unclosed frontmatter. In that case open_state's `check_state` then raises `RunError` before any dispatch.
- Consequences 3: the refusal writes only to stderr. The brief path writes the absolute checkout path into brief.md, as the plan requires.
- Consequences 4: `--lanes`, `--phase` and `--dry-run` all pass through `preflight`. `at task run` has no `--code-repo` flag, so a fresh run cannot set it. A CRLF state.md gives `{}`, but `check_state` fails on it too, so that is rare and safe.
- Consequences 5: nothing is persisted. The test asserts state.md is unchanged and no harness ran.
- Consequences 6: deleting the preflight check makes the `.calls`/exit-2 asserts fail. Comparing raw paths without `resolve()` would refuse `code_repo: .`, and the dry-run assert would catch that. Dropping the `state_front` call fails the brief `assertIn`.
- Weakest assumption: a `code_repo` that points to a subdirectory of the hub is refused. That fails safe and matches the Phase 1 ruling that the checkout must be a git toplevel.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-2/review.md