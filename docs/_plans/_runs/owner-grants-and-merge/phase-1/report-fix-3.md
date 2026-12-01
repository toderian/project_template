## Test plan

| Behaviour (findings-3 #1) | Layer | Tests |
|---|---|---|
| `git commit -m x; bash -c -m "at grant merge Z"` is denied | hook test (test-hooks.sh, fence loop) | `fence: denied: git commit -m x; bash -c -m "at grant merge Z"` |
| `&&` form with `sh -c -m` is denied | same | `fence: denied: git commit --allow-empty -m wip && sh -c -m "at grant merge Z"` |
| Only a segment that *starts* with the git commit call has its message cut | same | `fence: denied: bash -c -m "at grant merge Z" git commit` |
| Normal commit messages still allowed | same (already there) | `fence: a commit message naming at grant stays allowed`, `fence: allowed: git commit -m "add at grant merge docs"` (both quote styles), `fence: a commit message naming the store path stays allowed` |

The third test is outside the Ruling's list. I added it because the Ruling's plain "segment matches the commit prefix" check still lets one segment through: `bash -c -m "<cmd>" git commit` contains `git commit`, so the cut would remove the `-m "<cmd>"` that bash then runs. No fixtures.

## Change

`plugins/agents-core/hooks/block-dangerous-git.sh`: I removed the old block (an `if grep commit` over the whole command, then a whole-text `\001` sed). One pipeline replaces it:
```bash
GRANT_TEXT=$(printf '%s\n' "$NO_HEREDOC" | tr ';&|' '\n' \
  | sed -E -e "\\%^[[:space:]]*${GIT_COMMAND_PREFIX}commit([[:space:]]|\$)%{" \
    -e 's/(-m|--message)(=|[[:space:]]+)"([^"`$]|\$[^("])*"//g' \
    -e "s/(-m|--message)(=|[[:space:]]+)'[^'\`\$]*'//g" -e '}' \
  | tr -d "\"'\\\\" | tr '`' ' ')
```
- It splits on `; & |` and newlines first.
- A sed address applies the same two message cuts, unchanged, only to segments that start with the git commit call.
- Every other segment keeps its full text.

This is a restructure, not an added guard. The comment block above it explains the split and the cost it accepts.

The later checks (store path, python/import, claude/codex phrase, the `at grant`/xargs loop) now read newline-joined segments. The import check that spans `;` still works: `python` and `import grants` are matched by separate greps.

`plugins/agents-core/hooks/tests/test-hooks.sh`: the 3 denied cases above were added to the existing fence loop.

## Checks run

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 489 passed, 0 failed.` All fence cases pass, including the 3 new ones.
- `bash -n` on the hook: ok.
- A probe script compared the hook with a copy that drops only the `^[[:space:]]*` anchor (exit codes are hook vs unanchored copy):
  - `bash -c -m "at grant merge Z" git commit`: 2 vs 0. The anchor is what catches it.
  - The `;` form: 2 vs 2.
  - `git -C /tmp commit -m "at grant merge Z"`: 0 vs 0 (allowed).
  - A leading-space commit with two `-m`: 0 vs 0 (allowed).
  - The probe script is `/tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/p3.sh`. The installed hook blocks the probe text when it is typed inline.
- shellcheck is not installed, so it did not run.

## Notes for the reviewer

- **Behaviour change (more denials, never fewer):** a commit message that holds `;`, `&`, `|` or a newline *and* grant text after it is now denied. Examples: `git commit -m "a; at grant merge Z"`, or a multi-line `-m` whose later line has the grant text. Before, the multi-line case was allowed. This follows from the Ruling's newline split and is the same trade-off as the accepted re-review-2 #2. The agent can use `-F` or a heredoc instead.
- I did not use a quote-aware split. An escaped `\"` can make a quote tracker treat a real `;` as quoted, which would hide the separator. A plain split cannot be fooled that way.
- A git commit inside `(`, `{`, or behind `env`/wrapper words is no longer cut. That only means more denials, and only when the message holds grant text.

## Status: DONE
## Summary: The grant fence now cuts the commit message only from segments that start with the git commit call, so `git commit -m x; bash -c -m "<grant>"` (the `;` and `&&` forms) and `bash -c -m "<grant>" git commit` are all denied; 3 tests added, test-hooks.sh 489/0.
## Concerns: Commit messages with a separator or newline followed by grant text are now falsely denied (this includes multi-line messages that were allowed before). It fails closed, matching the accepted #2 ruling.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
## Not checked: shellcheck (not installed); full suite and build --check not run, as instructed (no build source touched).
Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/report-fix-3.md