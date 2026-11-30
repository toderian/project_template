All 4 findings are fixed. `bash scripts/tests/test-at.sh` gives 411 passed, 0 failed. I also undid each fix one at a time and its test failed every time.

1. **[C] Control characters:** added one shared helper, `printable()`, in `task_report.py`. It cleans each `Note:` line before the 80-char cut, the `.status` kind and text, and the whole printed line of `at task status` and `--line`. Plain `at run-guard status` uses it too (marker lines, status, count, sent names). Tests: "status output carries no escape byte from state.md, .status or the marker", "the Note: text is kept without its control bytes", "the .status kind is kept without its control bytes".
2. **[I] Outside paths:** a marker `state` path counts only if it is named `state.md` and sits under the repo or one of its worktrees (from `git worktree list --porcelain`). An unreadable `state.md` is now printed with a repo-relative path. Test: "at task status ignores a marker state path outside the repo or not named state.md".
3. **[M] Malformed marker line:** `marker_ids` skips a bare `state` line, so `--line` prints the valid ids and exits 0. Test: "run-guard status --line skips a malformed marker line".
4. **[M] Unreadable guard dir:** if listing it fails, only the marker runs are hidden; the repo's own runs still list. Test: "at task status lists the repo runs when the guard dir is unreadable" (uses `chmod 000`).
- **Optional minor, done:** the status-line test with a marker now only checks that the extra line appears.

## Status: DONE_WITH_CONCERNS
## Summary: All 4 review findings fixed, each with a test that fails without its fix; `test-at.sh` is green.
## Concerns: New Python is now 104 lines against the 90-line ceiling (the worktree check and the helper added about 14). `at task status` now runs one `git worktree list` per call.
## Files changed: `/home/vi/work/repos/project_template/plugins/agents-core/lib/task_report.py`, `/home/vi/work/repos/project_template/plugins/agents-core/lib/at.py`, `/home/vi/work/repos/project_template/scripts/tests/test-at.sh`
## Not checked: I did not run the full suite (by instruction). The worktree path is untested with a real second worktree.
