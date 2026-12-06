## Status: DONE
The note is in this reply, because Write refused the `report.md` path. The hook saves this reply to `phase-6/report.md`.
Cause found: the reviewer wrote `Report: <path> (I can't write files, so this reply is the report.)`. The hook took the whole text as the path, so the `*.md/` case pattern missed and the save was skipped silently. The brief's `Report:` line was a bare path. The same shape is in `phase-1/fix-2.md`, `phase-1/report.md`, `phase-3/report.md` and `phase-3/fix-1.md` (`(not written)`).
Replay: the real last message from transcript `agent-a01b67c4c205d3a3d`, with a scratch `AGENTS_RUN_GUARD_DIR` and `stop_hook_active=true`. Before the fix it wrote no file. After the fix it wrote `phase-4/re-review-1.md`.
Other skips ruled out: Status comes before `Report:`, the path is relative, and the agent type is `reviewer`.
Fix limit: only a parenthesised note is stripped, so a note without parentheses still skips.
Files changed:
- `plugins/agents-core/hooks/require-subagent-status.sh`: 1 line changed (one `sub()` in the awk).
- `plugins/agents-core/hooks/tests/test-hooks.sh`: +4 lines (one test).
Check: `bash plugins/agents-core/hooks/tests/test-hooks.sh` gave 1220 passed, 0 failed, in 4m28s (over two minutes; it ran in the background).
Criteria: cause with replay met; fix at most +10 lines with a test met; note written not met (it is this reply, not `report.md`). `build.py` not needed.
Outstanding: none.

Report: docs/_plans/_runs/template-run-friction/phase-6/report.md
## Cause (from the diff)
The save path took the whole `Report:` line as the path. A trailing parenthesised note made the `*.md/` case pattern miss, so the save was skipped silently. The fix strips ` (...)` after the path in the awk (`require-subagent-status.sh:106`); test at `test-hooks.sh:1106-1109`.
