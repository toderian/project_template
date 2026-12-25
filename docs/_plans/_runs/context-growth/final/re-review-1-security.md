Status: DONE
Verdict: PASS

By reading only; no command was run. Categories checked: A01 paths, A02 hostile git config and file modes, A05 quoting and injection, A10 failure paths, LLM01.

1. **Linked-worktree test: holds**, `plugins/agents-core/hooks/require-subagent-status.sh:57-62,76`
   - Quoting and options: both `cd` calls use quoted paths and `--`. The two `git rev-parse` calls run from inside `top`, so they need no `-C`.
   - Command execution: `--git-dir` and `--git-common-dir` read config and git directory pointers, not the index or objects. They start no fsmonitor, hook or fetch, so the two `GIT_*` guards are not needed. `check-ignore` keeps its guards (`:77`).
   - Redirecting the save: git output is only compared and never becomes a save path. A hostile `.git` file can only choose between the two destinations that existed before the repair.
   - Git failure: a failed `cd` counts as linked, so the guard directory is used. If both git calls fail, `cd ""` can succeed in bash and give "not linked", unlike the comment at `:56`. `check-ignore` then has to succeed too, so a broken repository still falls back to the guard directory.
2. **Marker `umask`: holds**, `plugins/agents-core/hooks/require-subagent-status.sh:129,174`
   - A new marker is 600 and new directories are 700. Both writes run in a subshell, so the umask does not leak. Existing directories keep their mode.
   - The new test checks only the guard directory's mode, not the marker file or `subagent-saved/`.
3. **Save guarantees: fails in one part, Low, not blocking**, `plugins/agents-core/hooks/require-subagent-status.sh:59-60`
   - Unchanged and holding: the filtered agent id (`:34`), no overwrite through `set -C`, and the reply written as data by `jq -j` (`:92`).
   - Failing: "prints only fixed text and the saved path". `2>/dev/null` stands outside `$(...)` on an assignment. Bash expands the assignment before it applies that redirection, so git and `cd` errors should reach the hook's stderr. On exit 2 the subagent receives that text as its next instruction.
   - Attack: a `.git/config` with an unknown `core.fsync` value should make git print a warning that quotes the value. An attacker who controls that file can already run commands through ordinary git use, so this adds little.
   - Fix: `own=$( { CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-dir)" && pwd; } 2>/dev/null ) || return 0`, and the same for `common`.
   - To confirm, `bash -c 'x=$(echo leak >&2) 2>/dev/null'` should print `leak`. In a scratch repository, `git config core.fsync INJECTED; git rev-parse --git-dir` should print a warning containing `INJECTED`.

New Critical or High findings: none. No security test was removed or weakened.
Not checked: the three load-sensitive test failures in the repair report were not rerun.
Report: docs/_plans/_runs/context-growth/final/re-review-1-security.md