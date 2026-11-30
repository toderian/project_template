## Status: DONE
## Verdict: PASS
## Findings: 3 (C:0 I:0 M:3)
1. [M] plugins/agents-core/lib/task_report.py:307: only the whole-line `printable(" · ".join(parts))` guards the phase-table cells and the run id. No test covers it. Case: a state.md row `| 1 | pend\033[2Jing |` makes the line unsafe if that wrap is ever removed, yet the suite stays green. The new test only puts its control bytes in `Note:`, which is cleaned on its own.
2. [M] plugins/agents-core/lib/at.py:1487: `from task_report import printable` is a second import style in the same function. Lines 1480/1484 use `import task_report` and `task_report.printable`. Use one form.
3. [M] plugins/agents-core/lib/task_report.py:278-280: `roots = [repo] + roots` after the try/except could fold into one line, saving about 2 lines toward the ceiling. Not required.
## Evidence
- C1 (control bytes) is fixed at the root. One helper, `printable()` at task_report.py:227, covers the whole `at task status` line, the `Note:` text before the 80-char cut, the `.status` kind and text in `marker_stop` (which also covers `--line`), and every plain `run-guard status` line (at.py:1490-1499). Its tests fail without it: the ESC byte would appear in `$ST_OUT`. `isprintable()` also drops U+2028, U+202E and NBSP, and keeps `·` (I checked).
- I1 (outside paths) is fixed. The path must be named `state.md` (line 281), and its resolved form must sit under the resolved repo or a worktree root (lines 284-286). The test has two cases, an outside path and an in-repo `notes.txt`. Each fails if its own check is removed: either way "secret" gets printed.
- (b) Containment holds for symlinks and `..` because both sides are `resolve()`d before the `x in sp.parents` test. I reran it in /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rv3 with a real repo and a linked worktree:
  - the worktree's `state.md` was accepted;
  - `docs/link/run2/state.md`, a symlink out of the repo, was rejected;
  - `docs/../../out/run2/state.md` was rejected.
- (b) Simplest sound check: yes. Without the worktree root, legitimate worktree runs would be dropped. A per-path `git rev-parse` would cost one call per path, where this costs one per `status` call. Paths with a newline break the non-`-z` porcelain parsing, but such paths are only excluded, which is safe.
- M (malformed line) is fixed. `marker_ids` needs `len(r) > 1` for `state`. `status_main` was already safe because `marker_rows` rejects rows with `len(r) <= 1`. Without the fix the test fails on IndexError (rc≠0).
- M (unreadable guard dir) is fixed. The try/except only wraps `iterdir`, so the repo-tree runs still list. The test uses `chmod 000`. As root it would pass without proving anything; acceptable.
- Optional minor: the status-line test now checks only the line count (test-at.sh:92).
- (a) 104 lines against a ~90 ceiling: I found nothing removable without losing a fix, apart from about 2-3 lines (finding 3, and merging the two `printable` layers at the cost of truncation accuracy). The ~14 lines over are the worktree check and the helper, and both answer findings. Overrun accepted.
- (c) I found no new bug. The unreadable message prints a path relative to its root (repo or worktree). That is a little ambiguous for worktree runs, but harmless.
- `bash scripts/tests/test-at.sh`: 411 passed, 0 failed (rerun now).
- Consequences 1, callers: `marker_stop` callers are at.py:1481 and task_report.py:302. Both now get cleaned strings, and neither compares them byte-for-byte except against "DONE", which is unaffected.
- Consequences 2, helpers: `git()` raises ReportError on a non-zero exit. That error is caught, and the roots fall back to `[repo]`.
- Consequences 3, new paths: only stdout, cleaned. No writes.
- Consequences 4, same invariant: `run-guard status` watcher line prints `marker.name`, which comes from the session id, not from file contents. n/a.
- Consequences 5, failure paths: the unreadable message no longer prints an absolute path.
- Consequences 6, what makes each test fail: an ESC byte in `Note:`, `.status` or the marker; an outside or misnamed state path; a bare `state` line; a guard dir with mode 000.
