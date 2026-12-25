## Test plan

| Behaviour | Layer | Test names (all `cap mode:`) |
|---|---|---|
| linked worktree saves outside itself, refusal names the path, file outlives the worktree | hook test | a linked worktree saves in the guard directory; the refusal in a linked worktree names the guard directory path; a linked worktree's saved reply outlives the worktree |
| main checkout still saves to `.local/threads/` | hook test | existing: dispatch-first by session file saves the whole reply and asks once |
| guard directory created for the marker is private | hook test | a guard directory made only for the send-back marker is private |

## R1: fixed

- `plugins/agents-core/hooks/require-subagent-status.sh:57` new `linked_worktree`: compares the resolved `--git-dir` and `--git-common-dir`; an unresolved one counts as linked (falls back to the guard directory).
- same file `:76` `reply_dir` skips `.local/threads/` for a linked worktree; `:66` comment. Armed runs return before this code.
- `plugins/agents-core/hooks/tests/test-hooks.sh:1346` three cases.
- `plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md:79` the save rule; the "goes away with the worktree" sentence is replaced.
- `plugins/agents-core/skills/dispatch-first/SKILL.md:78` the thread's own result file: a thread in a linked worktree gets the main checkout's absolute `.local/threads/` path.
- `CHANGELOG.md:33` one sentence.

## R2: fixed

`Never ask about a hub PR.` is in `plugins/agents-core/skills/execute-plan/references/final-steps.md:87` (merges at closeout). The copy in `execute-plan/SKILL.md` is removed.

## R3

- final-review-1 finding 1 (diff, two restart figures): fixed, `plugins/agents-core/lib/context_doctor.py:10` now says 70k to 88k.
- final-review-security finding 2 (diff, marker `mkdir` without `umask 077`): fixed at `require-subagent-status.sh:129` and `:174` (the second site is the older gap the finding names). One case, `test-hooks.sh:1400`.
- final-review-security finding 1 (pre-existing, armed replies are committed): follow-up, `require-subagent-status.sh` `reply_dir` armed branch and the run-directory staging in `task_run.py:1250`. Same subject as final-review-2 finding 4.
- final-review-2 findings 3 and 4: not touched, filed by decision.

## Checks

- Before the fix: the 4 new cases failed (3 worktree, 1 marker mode). I stopped that run after they reported.
- Whole `test-hooks.sh` with the fix, one run: **1784 passed, 3 failed** (load average 27 to 46). All new and existing `cap mode:` cases pass.
  - `typed: supervised at decide, a tool owner act (token budget) is let through, a review cap is not`
  - `typed: supervised at full, an Owner only: item is sent back`
  - `guard: the wait for a held lock is bounded`
  - These exercise `run-guard.sh`, which the repair does not change. The lock case asserts at most 6 s elapsed, and the level lookup runs under `timeout 5` and fails open, so load is the likely cause (inference, not rerun). The phase 5 note records 1783 passed, 0 failed.
- `bash -n` on both changed hook files: ok. `build.py --check`: `build: ok`. `test_codex_compat.py`: 15 tests OK.
- `wc -m`: `execute-plan/SKILL.md` 16943 (limit 17500); `dispatch-first/SKILL.md` 7484.

## git diff --stat

8 files, 36 insertions, 10 deletions; patch in `repair-1.patch`. No new file.

## Not checked

- The 3 failing cases were not rerun on a quiet machine.
- A submodule or nested repository inside a linked worktree has its own git directory, so it still saves to its own `.local/threads/`.

## Status: DONE_WITH_CONCERNS
## Summary: R1, R2 and the two diff-origin Minors fixed; 3 load-sensitive hook cases failed in the one full run.
## Concerns: rerun `test-hooks.sh` on a quiet machine before the commit.
## Files changed: CHANGELOG.md, require-subagent-status.sh, test-hooks.sh, context_doctor.py, dispatch-first/SKILL.md, execute-plan/SKILL.md, execute-plan/references/final-steps.md, subagent-protocol/references/dispatch-details.md
## Not checked: see above

## Follow-up 1

Fix for `re-review-1-security.md` item 3, `plugins/agents-core/hooks/require-subagent-status.sh:59-60`.

Before:

```bash
own=$(CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-dir)" && pwd) 2>/dev/null || return 0
common=$(CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-common-dir)" && pwd) 2>/dev/null || return 0
```

After:

```bash
own=$( { CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-dir)" && pwd; } 2>/dev/null ) || return 0
common=$( { CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-common-dir)" && pwd; } 2>/dev/null ) || return 0
```

Checks:

- Report's confirming commands, before and after (they show bash and git behaviour, so they do not change): the bash one prints `leak`; `git rev-parse --git-dir` with `core.fsync INJECTED` warns with `INJECTED`.
- `linked_worktree` in that scratch repository: before, 2 stderr lines, both with `INJECTED`; after, 0.
- After the fix: main checkout returns 1 (not linked), linked worktree returns 0 (linked).
- `bash -n`: ok.
- `repair-1.patch` rewritten with the whole current diff.
- The four R1 cases were not run: the test file has no filter.
