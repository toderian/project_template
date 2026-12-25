## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control and path handling, A02 configuration (hostile git config), A04 data at rest, A05 injection and quoting, A09 failure-path data exposure, A10 error handling, LLM/agent output handling
## Findings:
F3: closed. F4: closed. F1 save path: no Critical or Important defect. No new findings.
## Tests at risk: none (`fix-1.patch` only adds test cases)
## Summary: F3 and F4 are closed; the new save is safe as a hook surface; 0 Critical, 0 Important, 0 Minor.
Report: docs/_plans/_runs/context-growth/phase-5/re-review-1-security.md

## Evidence
All checks are by reading; no test or command was run. `report.md` claims (test counts, the lazy-fetch reproduction) are not re-verified. In this section, "hook" is `plugins/agents-core/hooks/require-subagent-status.sh`.

**F3, closed: hook:68**
- `check-ignore` runs with `GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=` and still has `-c core.fsmonitor=false`. The assignments prefix that `git` command, so they do not persist in the hook.
- The empty but set `GIT_ALLOW_PROTOCOL` allows no transport. It therefore also covers git versions that do not know `GIT_NO_LAZY_FETCH`.
- The phase has two other git calls, and neither reads the index or objects: `rev-parse --show-toplevel` (hook:67) and `config --local --get` (`plugins/agents-core/hooks/lib/dispatch-on.sh:29`, moved from `dispatch-mode.sh`).
- No test pins the two variables.

**F4, closed: hook:82-83**
- `umask 077` is set in the `mkdir` subshell and again in the write subshell, before the redirection opens the file. New files are 0600 and new directories are 0700.
- Both are `( ... )` subshells, so the umask does not reach the marker writes (hook:120, 165) or the `Report:` save (hook:153).
- A directory that already exists keeps its mode, but the reply file in it is still 0600.
- `plugins/agents-core/hooks/tests/test-hooks.sh:1385-1387` checks both modes under a caller umask of 022.

**F1, save on the no-status path: hook:189-193**
- File name: an agent id with `/` or `..` counts as no id, and the rest is reduced to `A-Za-z0-9._-` (hook:34). Removing characters could still leave `..`, but the name then becomes `..-1.md`, which stays in the directory. An empty id fails the save (hook:80).
- Quoting: every expansion of the directory, id and counter is quoted. The reply goes through `printf '%s'` and `jq -j`, so it is never evaluated or used as a format string.
- No overwrite: `set -C` (hook:83) refuses an existing regular file and a dangling symlink. The counter then advances, up to 99.
- Scope: `reply_dir` fails when the session is neither armed nor dispatch-first (hook:63-66), so other sessions save nothing.
- Message: hook:191 prints only `${OUT}`, after a successful save. It prints no reply text. The path is absolute, like the existing cap refusal (hook:121-122).
- Failure path: a failed save prints no path, and the refusal still exits 2 (hook:193), pinned by `test-hooks.sh:1368`.
- Loop: this path writes no marker. The second stop passes on `stop_hook_active` (hook:177-181), as it did before the fix.

**Remaining risk**
- The four items in `followups.md` stay open by decision and are not counted: partial files after a write failure, the `Saved:` path after a `Report:` save, a symlinked `replies` directory, and no pruning.
- The new save adds one more way to reach three of them: partial files, the symlinked directory and no pruning. It does not raise their severity.