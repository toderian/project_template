## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] plugins/agents-core/hooks/tests/test-hooks.sh:1216: every brief-path test uses `docs/tasks_manager/...`, which already passed the old `*task*brief*` pre-filter. So the new `pre:*brief.md*` case at context-guard.sh:21 has no test. Without it, an Edit of `/r/docs/_plans/_runs/slug/phase-2/brief.md` would pass whenever the payload holds no "task" before "brief". Fix: add one `_plans/_runs/<slug>` Write case. That test fails if the filter is removed.
2. [M] context-guard.sh:43: the apply_patch branch assumes Codex puts the patch in `tool_input.command`. The report says this payload was not checked live. If Codex uses another field, the refusal silently fails open, which is a missed refusal, not a crash.

## Evidence
- Item 1, fixed at the root. The hook is in both Write|Edit groups: hooks.json:10, and hooks.codex.json, regenerated with the `Write|Edit|apply_patch` matcher. I probed absolute paths with `.ctx` present:
  - `/r/docs/_plans/_runs/slug/phase-2/brief.md` (Edit): rc=2
  - `.../phase-2/report.md`: rc=0
  - `/r/src/brief.md`: rc=0
  - The test covers the tasks_manager absolute path (rc=2) and the same path without `.ctx` (rc=0).
  - Bash `case` lets `*` match `/`, so both run trees match `*/_runs/*/phase-*/brief.md`.
  - The test fails without the FILE branch: the report says so, and the fallback grep alone gives rc=0.
- Item 1, cost. The string pre-filter at :20-23 still runs before any jq fork. An ordinary Write is caught by the filter only if "brief.md" or "task…brief" appears in it. Even then it exits at the `[ -d GUARD_DIR ]` check or the marker check before `.ctx` is read. Q3 ruled the whole-payload filter acceptable.
- Item 2: test-at.sh:507-526 has 8 cases. They cover the budget configured in the cwd, `0` = off, a non-numeric value giving the default, supervised, an unreadable transcript, and DONE. GIT_CONFIG_GLOBAL isolation keeps the result deterministic. Removing the config read fails the lower-budget and 0 cases.
- Item 3: the `block` parameter already existed (sup_digest.py:354-357). The new case uses `block = len(after) + len(target)//2`, so the block edge falls inside the target line. Without the `tail` join, the cut line never parses and the result is a fallback, not 1007. The test fails without the fix.
- Item 4: run_watch.py:479-481 checks the existing `self.supervised`. It still never restarts. The new test checks that argv is empty and that no notes were sent under `sup_env`. Without the guard, notes would be non-empty.
- Item 5: SKILL.md:222-223 and run-state.md:110-111 both say a re-arm clears `.ctx`.
- Item 6: context-guard.sh:51 makes AT absolute with `cd …/../bin && pwd` before the cd to CWD. The new relative-path test (`CTX_HOOK=hooks/context-guard.sh`) fails with the old line, because `at` would resolve against CWD.
- New bugs: none found. A Write payload with no file_path and no patch header falls through to the old grep, so no false refusal. A failed `cd` gives `/at`, the `-x` check fails, and the hook fails open as before.
- Consequences:
  1. No signature changes. `last_context` already took `block`.
  2. jq `// ""` gives an empty FILE, so the old grep path runs.
  3. The new path writes only exit 2 and the note on stderr. Nothing is persisted.
  4. A Bash heredoc or `cat >` write of brief.md is still not refused. This is outside the finding's scope.
  5. A refusal logs nothing secret: the note holds only the digits from `.ctx`.
  6. Failing inputs per check: tasks_manager Write gives rc=2 (pass). `_plans` Write is untested (M1). Relative hook path, small block, and supervised HANDOFF each fail without their fix.
- Checks run: test-hooks 415/0, test-at 419/0, test_sup_digest OK, test_run_watch OK.

Files: /home/vi/work/repos/project_template/plugins/agents-core/hooks/context-guard.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
