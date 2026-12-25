# Phase 5 report: the reply cap holds for every agent type

## Test plan

Lowest layer for every row: the hook run on a JSON payload, cases in `plugins/agents-core/hooks/tests/test-hooks.sh`, block "Reply cap by session mode". Fixtures: three tiny git checkouts and one plain directory, built in the harness work directory (under 20 lines).

| Behaviour | Test names (prefix `cap mode:`) |
|---|---|
| Cap and short form unchanged | existing `cap:` cases |
| Armed or dispatch-first caps any type; saved whole; asked once | session file on, git default, armed wins over dispatch-first |
| Type without status contract not asked for Status | unlisted type, role type |
| Neither, session file off, supervisor env, sdk entrypoint, short reply, no agent id, id with `/` or `..` | unchanged cases |
| Save directory and its fallback | not-ignored checkout, no checkout |
| Save failure passes whole | threads path is a file |
| Second stop passes, long reply saved (marker, status, no status) | second stop cases |
| Missing helper degrades (brief warning; outside the checklist) | missing helper cases |

## Why a long reply passed before

No agent type was exempt. `cap_check` returned early when: the session armed no `state.md` (dispatch-first or not); on the second stop (warning only, nothing saved); when the input had no `agent_id`; when the save or marker write failed. A second stop with no status line also passed with nothing saved. No `Report:` path condition played a part: the removed `cap_check` lines read neither a `Report:` line nor a path.

## What changed

- New `plugins/agents-core/hooks/lib/dispatch-on.sh`: `dispatch_owner_session` (the environment and entrypoint exits), `dispatch_dir`, `dispatch_mode_on <session> <cwd>`. Both hooks decide dispatch mode only through it.
- `dispatch-mode.sh`: uses the helper; exits 0 if it cannot be sourced. Same behaviour otherwise.
- `require-subagent-status.sh`: `reply_dir` (where, and whether the cap applies), `save_reply`, `cap_pass` (second stop). Used on all three second-stop paths. An agent id with `/` or `..` counts as no id. A type without the status contract is not asked for a status line.
- Skill text: the cap bullet in `subagent-protocol`, save locations in its `references/dispatch-details.md` §"Over-cap replies", one sentence in `dispatch-first`.

Save location: armed run `<run dir>/replies/` (armed wins; a DONE run still counts); else `.local/threads/` of the checkout of the payload `cwd` when `git check-ignore` accepts the file; else `replies/` in the run-guard directory. A failed save passes the reply whole, exit 0.

Per session mode: armed: capped (as before, plus the second-stop save and no status request for unlisted types). Dispatch-first: now capped. Neither: unchanged.

## Test first

Before the hook change, temporary driver (status, cap, new and first dispatch blocks of `test-hooks.sh`): `SUMMARY: 79 passed, 12 failed`. Failing:

- dispatch-first by session file, got `0:differs`
- unlisted type short form, got `0:0`
- role type in dispatch-first, got `0:0`
- dispatch-first by git default, got `0:differs`
- not-ignored checkout and no checkout, got `0:differs`
- second stop after send-back, with status, without status, armed without status, got `0:differs`
- missing and broken helper, `dispatch-mode.sh` (it did not use a helper yet)

The other new cases (neither, off, environment, short reply, no id, save failure) describe unchanged behaviour and passed before and after. The bad-id cases also passed before, because nothing was saved in dispatch-first at all.

After the change: `SUMMARY: 91 passed, 0 failed`. Driver deleted.

## Checks

- `bash -n` on `require-subagent-status.sh`, `dispatch-mode.sh`, `lib/dispatch-on.sh`, `lib/paths.sh`, `lib/run-open.sh`, `tests/test-hooks.sh`: ok.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`, run 1: `Summary: 1771 passed, 1 failed.` (`dispatch: no jq prints nothing`: with an empty PATH the `source` line printed `dirname: command not found`). Fixed with `${BASH_SOURCE[0]%/*}` in both hooks.
- Same command, run 2 (final code): `Summary: 1772 passed, 0 failed.`
- `python3 scripts/tests/test_codex_compat.py`: OK.
- `python3 scripts/build.py --check`: `build: ok`.
- `wc -m`: `subagent-protocol/SKILL.md` 16574, `dispatch-first/SKILL.md` 7342.

The dispatch allowed the full `test-hooks.sh` run, so it is not deferred.

## Diff stat (files of this phase)

`test-hooks.sh` also holds earlier phases' changes; `lib/` and `subagent-protocol/` new files other than `dispatch-on.sh` belong to earlier phases.

```
 plugins/agents-core/hooks/dispatch-mode.sh         |  16 +--
 plugins/agents-core/hooks/lib/dispatch-on.sh       |  30 +++++
 .../agents-core/hooks/require-subagent-status.sh   |  73 ++++++++---
 plugins/agents-core/hooks/tests/test-hooks.sh      | 137 +++++++++++++++++++--
 plugins/agents-core/skills/dispatch-first/SKILL.md |   2 +
 .../agents-core/skills/subagent-protocol/SKILL.md  |  86 ++++---------
 .../references/dispatch-details.md                 |  84 +++++++++++++
 .../subagent-protocol/references/long-jobs.md      |  12 ++
 .../references/research-dispatch.md                |  10 ++
 9 files changed, 344 insertions(+), 106 deletions(-)
```

## For the reviewer

- The `.local/threads/` check runs `git check-ignore` with `core.fsmonitor=false`; a symlinked `.local` or `threads` makes it fail, so the guard directory is used.
- A reply saved under a separate worktree's `.local/threads/` goes away with the worktree.
- Nothing prunes `replies/` in the run-guard directory (marked with a `simplicity:` comment). `at run-guard arm` prunes files and `.sent` directories only.
- A reply whose report was already saved to its `Report:` path and is still over the cap on the second stop is also copied into the replies directory.
- A missing or broken helper leaves the cap to armed sessions.

## Deferred checks

- `bash scripts/tests/run-all.sh`

## Status: DONE
## Summary: reply cap now holds for every agent type in armed and dispatch-first sessions
## Files changed: plugins/agents-core/hooks/lib/dispatch-on.sh (new), plugins/agents-core/hooks/require-subagent-status.sh, plugins/agents-core/hooks/dispatch-mode.sh, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/skills/subagent-protocol/SKILL.md, plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md, plugins/agents-core/skills/dispatch-first/SKILL.md
## Not checked: run-all.sh and live tests; a real SubagentStop from a harness in dispatch-first mode

## Fix round 1

- F1 `require-subagent-status.sh`, status refusal: a reply over the cap is saved with `save_reply` and the refusal gets one more line naming the file. A failed save, no agent id or an unarmed session leave the refusal as it was. The added line says "Unless your brief names `Report: <path>`, do not retype it": without that exception, a role reply would send only the block and the `Report:` file would hold a stub. Tests: role type and empty type, armed and dispatch-first (first and second stop), plus the failed-save refusal.
- F2 `dispatch-first/SKILL.md`, brief template: 20 lines changed to 15.
- F3 `require-subagent-status.sh`, `check-ignore`: `GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=` added. It is the only git call of this phase that reads the index or objects. Check from `review-security.md` detail 1, git 2.43.0, temporary directory outside both checkouts: without the variables `rc=1`, `RAN present`; with them `rc=1`, `RAN absent`.
- F4 `save_reply`: `umask 077` in two subshells (directory creation, write). Test: file `-rw-------`, created directory `drwx------` under caller umask 022. No pruning.
- F5 `subagent-protocol/SKILL.md` cap bullet names the role-type parts and the pass-whole cases; `references/dispatch-details.md` keeps the save locations and the unlisted-type wording, without the two repeated sentences.
- F6 added one sentence to "Why a long reply passed before".
- F7 no existing case pinned a done run; added `cap mode: an armed run that is done is still capped` (passed before the fix: it pins current behaviour).

Checks:

- New cases before the fix (temporary driver, status and cap blocks): `SUMMARY: 93 passed, 9 failed` (8 for F1, 1 for F4). After: `SUMMARY: 102 passed, 0 failed`.
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 1783 passed, 0 failed.`
- `bash -n` on the hook and test files: ok. `python3 scripts/build.py --check`: `build: ok`. `python3 scripts/tests/test_codex_compat.py`: OK.
- `wc -m`: `subagent-protocol/SKILL.md` 16715, `dispatch-first/SKILL.md` 7342.
- Not run: `scripts/tests/run-all.sh`.

## Status: DONE
