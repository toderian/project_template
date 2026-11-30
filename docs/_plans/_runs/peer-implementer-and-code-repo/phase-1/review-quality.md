## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:0 M:4)
1. [M] plugins/agents-core/lib/peer.py:345 — An empty reply is counted and exits 0. If the peer CLI returns empty stdout without raising `RunError`, `parse_status` gives `MISSING`, which is not in `UNCOUNTED`. That run uses up a cap slot and the orchestrator sees exit 0 with status `MISSING`. `cmd_run` treats the same case as unavailable (exit 3). Fix: refuse an empty message before counting, the same way `cmd_run` does.
2. [M] peer.py:262-266 and peer.py:284-285 — `state.md` frontmatter is read and parsed twice, in two ways: a regex in `implementer_peer` and a dict in `implementer_checkout`. This is a third copy of the parser in `check_state` (task_brief.py:247-253). `shrink`: parse once into a dict and use `front.get("implementer")`.
3. [M] peer.py:310-330 — `reuse`: the harness setup, the status-reminder retry and the `Peer: ...` header write repeat `cmd_run`:385-403 almost line for line. The import pattern at peer.py:282-283 also repeats `sup._brief()` (sup.py:484). This is pre-plan code, so it does not count against the phase Shape.
4. [M] scripts/tests/test-at.sh ("a NEEDS_CONTEXT reply is not counted") — The test never checks the exit code or that the CLI started. A run that was refused before dispatch would also leave 3 lines, so the test can pass without a NEEDS_CONTEXT reply. The test does fail when NEEDS_CONTEXT is counted (4 lines). Add `assert_eq "$PEER_RC" "0"` and an assert on the reply.

## Evidence
- **Refusals** (peer.py:279-298): each checklist case gives exit 2 with checkout, branch seen and fix: not git, detached, `branch:` missing or `unknown`, branch differs. Refusals happen before any CLI starts (`assert_missing "$PEER_CALLS"`). The `unknown`, wrong-branch and hub-branch-vs-code_repo tests would fail if the comparison used the hub. The detached and not-git paths are untested, as the report says; the brief did not ask for those tests.
- **Cap**: the runs file is counted before dispatch, and `>= 4` gives exit 5 with the exact text. The fifth-run test deletes `PEER_CALLS` first, so "no CLI started" is a real check. `RunError` is not counted; `MOVED_HEAD` is counted after the reply is saved. Both are defensible.
- **HEAD-moved**: `before`/`after` both use `head_sha(checkout)` (`repo = checkout`, peer.py:308). Model defaults are taken earlier from `configured(<caller repo>)` in `implementer_peer`, as the spec asks.
- **Hub**: `rev-parse --show-toplevel` of the state file's resolved parent, then `code_checkout(front, hub).resolve()`. The code_repo test proves the edit lands in `IMPL_CODE` (codex `-C`) and not in the hub.
- **Frontmatter parsing** is safe after `implementer_peer`, which already requires a leading `---`. A trailing `# comment` copied from the run-state.md template would break both parsers. That case is rare; documenting it is enough.
- **task_brief.py**: net +4 (+6/-2). `check_state` behaviour is unchanged (the warning still uses the raw `code_repo`). The unit test covers unset, relative and absolute values.
- **Size**: peer.py is flagged at +147 in total. Size.md and the report put the phase share at about +58 against a Shape of +60. A rough count of the phase-only hunks (implementer_checkout ~23, phase/cap/checkout lines in run_implementer ~16, argparse/signature ~6) agrees. Justified. Tests add +39 on top, within +60.
- **at.py**: `find_tasks_root()` returns `None` when agents-tasks is missing, so the reviewer roles never fail on it. `implementer_checkout` reports the missing plugin with exit 2.
- Consequence 1: `peer.main` and `cmd_run` gained an optional `tasks_scripts`. The only caller is at.py `cmd_peer`, which was updated; the default `None` keeps other callers working.
- Consequence 2: `_git_out` returns `None` on a non-zero exit or empty output, so detached HEAD shows as `seen=None`, which is correct. `code_checkout` falls back to `root` when unset.
- Consequence 3: new writes are `phase-N/implementer-runs` (append), `--out`, and the peer's edits in the checkout. Refusals print to stderr (exit 2) or stdout (exit 3/5).
- Consequence 4: `cmd_run` reviewer timeout changed to `args.timeout or 900`, so the old default is kept. Reviewer paths are otherwise untouched.
- Consequence 5: nothing secret is logged. A `RunError` prints a one-line reason, saves no reply and counts nothing (see finding 1 for the empty-reply case).
- Consequence 6: counting `NEEDS_CONTEXT` would make the count 4 and fail the not-counted test. An off-by-one in the cap (`> 4`) would give exit 0 and fail the fifth-run test. Comparing the hub branch instead of the code checkout's would fail the "hub's branch does not satisfy" test.

Report: docs/_plans/_runs/peer-implementer-and-code-repo/phase-1/review-quality.md