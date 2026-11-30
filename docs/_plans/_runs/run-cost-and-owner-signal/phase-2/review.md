## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 4 (C:1 I:1 M:2)
1. [C] plugins/agents-core/lib/task_report.py:281,287 and plugins/agents-core/lib/at.py:1484: neither `at task status` nor `--line` strips control characters from what they print. I reproduced it: a `state.md` line `Note: evil \033]0;pwned\007\033[2J` printed the raw OSC and CSI bytes. A `.status` with `kind=WAIT\033[31mING` reached both commands raw, and so reached the status line. The hook's printable-ASCII rule (`ascii()`, run-guard.sh:58) only applies when the hook writes the file. A session can write `.status` itself, and it can write `Note:` lines in a committed `state.md`. Fix: drop non-printable characters from every printed field (`''.join(c for c in s if c.isprintable())`) in one helper that both paths use.
2. [I] plugins/agents-core/lib/task_report.py:265: marker `state` paths go into the run list without checking that they sit inside the repo or are named `state.md`. The cwd filter only checks `meta cwd`. I reproduced it: `state\t<scratch>/outside.txt`, with cwd set to the repo, printed `rv2 · 0/1 committed · … · Note: secret from outside`. The unreadable branch also echoes the absolute path. `arm` accepts any file (at.py:1519), so the read side has to do the bounding: keep only `sp.name == "state.md"` and paths under the repo or a worktree of it.
3. [M] plugins/agents-core/lib/task_report.py:249: `marker_ids` throws IndexError on a bare `state` line. The `--line` path never passes rows through `marker_rows`' shape check. I reproduced it: a marker containing just `state` makes `at run-guard status --line` print a traceback and exit 1. statusline.sh hides this with `2>/dev/null || true`, so the status line itself is unaffected.
4. [M] plugins/agents-core/lib/task_report.py:260: `guard.iterdir()` on an unreadable guard dir raises PermissionError, so `at task status` crashes and the repo-tree runs are never listed. I reproduced it with `chmod 000`. Fix: wrap it in `try/except OSError`.
## Evidence
- Checklist 1 (`at task status`): it reads both run trees plus cwd-filtered marker state lines, and parses rows with `task_run.State` (task_report.py:273), with no new parser. Fields, the 80-char cuts and id filtering are all present. The tests at test-at.sh:+509-531 cover the plan's Checks. Met, apart from findings 1-2.
- Checklist 2 (`--line`): at.py:1479-1485 prints `run <ids> · <kind> <text[:60]>`. It prints nothing without a marker, with no session id (at.py:1464), or when the last stop is DONE. Tests are at test-at.sh:+500-506. Met.
- Checklist 3 (statusline.sh:127-132): it uses the same guard dir rule as `run_guard_dir` (at.py:1424). The id regex has no `/`, so it cannot traverse. `-f` is false on an unreadable dir. With `set -u`, `${HOME:-}` is safe. I checked: an empty session id, an unreadable dir and no marker each give no third line and rc=0. 11 lines, within the 12-line limit.
- Checklist 4: the report cites the session_id docs. I did not re-fetch them. Plausible.
- Checklist 5: SKILL.md:65-67 extends Phase 1's rule. The old "status reply starts with that line" clause moved to the new bullet, so nothing is duplicated. Met.
- Checklist 6: README:88 has one entry. Met.
- Checklist 7: the stub-`at` statusline test sits next to the existing statusline tests (test-at.sh:+83-93). Met. Minor overlap: the marker case asserts the full `--line` string again, which test-at.sh:+505 already proves.
- Shape: about 75 lines of Python in task_report.py plus about 12 net in at.py comes to about 87, within 90. No new module. Within limits.
- State added: `MARKER_SIDE` (skips the guard's side files), `PLANS_RUNS`, and the `--line` quiet early return. Each one serves a listed step.
- Consequences 1: `cmd_task` and `cmd_run_guard` are the only callers. No signature changed.
- Consequences 2: `State.__init__` raises ValueError when there is no front matter. That is caught at task_report.py:274. `marker_stop` catches OSError only, and `partition` cannot raise.
- Consequences 3: the new paths write nothing. They print untrusted text to stdout (finding 1) and read paths named by the marker (finding 2).
- Consequences 4: plain `at run-guard status` (at.py:1490-1494) also prints marker and `.status` lines raw. That predates this diff, but it has the same class of problem as finding 1.
- Consequences 5: failure paths log only tracebacks (findings 3-4). The status line throws stderr away. Nothing is persisted.
- Consequences 6: the stub test fails if the inline `-f` check is removed (the report says this was tried). No test fails on a control byte, an outside path or a malformed marker. Those inputs are the repros above.
- Repro scratch: /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rv2
