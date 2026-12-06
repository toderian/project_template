Fix round 1 is done. `bash scripts/tests/run-all.sh` passes (rc 0, `test-hooks.sh` 1198 passed, 0 failed; one more than before, the new item-3 check). I wrote no report file, so this reply is the record.

- **Item 1:** I replaced the duplicated marker parsing with one shared `armed_states()` helper. `armed_roots()` and `cap_check` both use it, and `armed_run_dir()` is gone. `git diff --numstat HEAD` for `require-subagent-status.sh` is 52 added, 12 removed, so net +40. The plan's ceiling reads "+40 lines" and the review counted added lines only (+46, no removals), so 52 added still exceeds it on that count. Behaviour and existing tests are unchanged.
- **Item 2:** Left as is. Nothing in this repo or the seed already git-ignores `replies/`, and the plan allows no new mechanism, so this goes to followups. Untracked reply files under `_runs/<id>/replies/` would be picked up by a phase commit that stages the whole run directory.
- **Item 3:** Done. An unarmed, already-continued subagent is silent again, and so is an unarmed second stop after a marker. The cap warning now prints only in armed sessions. I added one test for this ("an unarmed already-continued subagent passes silently") to the cap block.

## Status: DONE

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-3/fix-1.md (not written; this reply is the record)
