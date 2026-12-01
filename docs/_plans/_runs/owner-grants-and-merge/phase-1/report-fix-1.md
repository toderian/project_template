# Phase 1, fix round 1: report

I could not write `report-fix-1.md` myself: the Write tool refuses report files from a subagent. The full report is this reply, and the stop hook saves it to the `Report:` path below.

All eleven findings are fixed as ruled and the touched tests pass. Three things are still open:
- **5a is partly unverified.** That headless `claude -p` sets `CLAUDE_CODE_ENTRYPOINT=sdk-cli` comes from the CLI binary's text, not a live run.
- **`codex exec` has no marker** I could find, so the 5b fence is the only guard there.
- **The plan text still names the `git config agents.hubRepo` marker.** Per ruling 6, the orchestrator updates it.

## Test plan

| Finding | Lowest layer | Test(s) |
|---|---|---|
| 1 `Repos` slugs | CLI `at grant check hub` (test-at.sh) | `is_hub: a mixed repo whose slug is not mapped -> not hub` (directory `grant_mixed`, slug `grant-mixed`), `... slug maps to itself -> not hub`, `an unmapped second slug is not code elsewhere`, `a Repos slug mapped to another checkout counts as code elsewhere` |
| 2 bold label | CLI | `owner-only: a bold label still matches its items` |
| 3 `at grant` forms | hook (test-hooks.sh) | `fence: denied:` for `"at" grant merge …`, `bash -c "at grant …"`, `python3 "$P/lib/at.py" grant …`, `echo grant merge … \| xargs at`. Still allowed: `fence: a commit message naming at grant stays allowed`, `fence: a commit message naming the store path stays allowed` |
| 4 python import | hook | `fence: denied: python3 -c "import grants; grants.record(1)"`, `fence: denied: python3 -c "from grants import record"` |
| 5a headless session | hook | `grant: a headless claude -p session (CLAUDE_CODE_ENTRYPOINT=sdk-cli) records nothing` |
| 5b child session | hook | `fence: denied:` for `claude -p "allow merge …"`, `/usr/bin/codex exec "autonomy full …"`, `echo "revoke merge …" \| claude -p`. Still allowed: `fence: claude without a grant phrase stays allowed` |
| 6 hub marker | CLI and hook | `is_hub: a git config marker no longer counts`, `at grant hub marks a checkout`, `is_hub: the owner's at grant hub marker -> hub`, `is_hub: at grant unhub removes the marker`, `fence: denied: at grant hub .` |
| 7 all-or-none write | no new test | The existing tests `grant: one bad line among good ones records nothing` and `grant: an unwritable store dir … records nothing` still pass. Testing a failure between two renames would need fault injection, which is not worth it here. |
| 8 notification key | hook | `grant: the same grant twice in a session is notified once` |
| 9 typed pack and profile | hook | `grant: a typed pack scope writes the pack file`, `grant: a typed autonomy on a profile writes the profile file` |
| 10 parser space | no test | One-character fix |
| 11 duplicate assert | CLI | Folded into `a profile merge grant is refused with exit 1` |

No fixture files: each test builds its repos inline in a temp directory.

## Changes, per finding

1. **Repos slugs.** A slug in the `Repos` row now counts as "code elsewhere" only when `<repo>/.local/repos.map` maps it to a different checkout. An unmapped slug counts as not elsewhere, so the repo is not treated as the hub.
   - I did not read `.config/repos.project.md`. The map alone settles the question: the repo's own slug, if mapped, points at itself, and if unmapped it is unknown. Both cases fail closed.
2. **Bold label.** Matching now ignores `*`, `_` and backticks around items, so `**Owner only:** merge, push` matches `push`.
3. **`at grant` fence.** The fence now reads the command with quote characters removed but their content kept, the way the push check does.
   - The only text cut out first is the message of `git commit -m` / `--message`, and only when the command runs `git commit`.
   - It covers `at`, `at.py` and `xargs … at`. With `xargs`, the command is denied whenever the text also contains the word `grant`.
   - `at grant show` and `at grant check` stay allowed, judged per segment.
4. **Python access to `grants.py`.** Denied when python runs `grants.py` as its script, or when the text has python plus `import … grants`, `from grants`, or `grants.record|set_hub|from_prompt`.
   - The import match looks at the whole command on purpose. `-c "a; import grants"` contains a `;`, so a per-segment check would miss it.
   - The script match needs the path right after `python [flags]`. A per-segment draft of this check blocked my own command, which only ran `wc -l` on `grants.py`.
   - The hook comment now says that a store path built from variables is the same-uid limit the plan's Risks accept.
5. **Headless and child sessions.**
   - **a.** The hook records nothing when `CLAUDE_CODE_ENTRYPOINT` starts with `sdk`. Evidence, from a text search of the installed `claude.exe` (no model call):
     - the CLI runs `s.set("CLAUDE_CODE_ENTRYPOINT", e ? "sdk-cli" : "cli")`;
     - an inherited `cli` value is reset to `sdk-cli` when `e` is set;
     - `qae()` treats `sdk-ts`, `sdk-py` and `sdk-cli` as SDK sessions.

     Not verified: that `e` means `-p` (non-interactive), and that hook processes inherit the value. I found no marker for `codex exec`.
   - **b.** The fence denies a segment that starts with `claude` or `codex` (any path, optionally after `env` or `VAR=` prefixes) when the command contains a grant phrase.
6. **Hub marker.** The `git config agents.hubRepo` marker is gone.
   - `at grant hub <path>` writes `hub.json` under that checkout's repo key; `at grant unhub <path>` removes it.
   - `is_hub` now trusts only `hub.json` and the active supervisor profile's hub.
   - Status output shows the marker as `grant hub: this repo is the hub`.
   - The fence denies `at grant hub`, since only `show` and `check` are allowed.
7. **All-or-none write.** `record` writes every temp file first and renames only after all of them are written. A failure while writing removes the temps and leaves the store unchanged.
   - `_read` is gone; reads use `sup_state.read_json`, which never creates directories.
   - `sup_state.write_json` does not fit, because it renames each file as soon as it writes it.
   - `set_hub` uses the same write path.
8. **Notification key.** The hook now passes `--event grant-<cksum of the recorded lines> --session <session_id>` to `at notify`. With no session id it sends without a key, because `at notify` requires both.
   - The `GRANT` case is removed from `run-guard.sh`, which is now identical to HEAD.
   - Limit: the dedupe only works where the run-guard directory exists, because `at notify` will not create its parent. A session that never armed the guard is notified of a repeated grant again. That is existing `at notify` behaviour.
9. **Typed pack and profile.** Hook tests added for `allow merge pack px` and `autonomy decide profile p1`, using a test supervisor profile whose hub is the test repo.
10. **Parser.** Restored `add_parser("peer", help=`.
11. **Duplicate assert.** The two profile-merge asserts are now one exact-output assert.

Test harness: the hook test helper `grant_hook` now unsets `CLAUDE_CODE_ENTRYPOINT`, so the suite still passes when run from a `claude -p` session. It also points `AGENTS_RUN_GUARD_DIR` at a temp directory, so the dedupe test never writes into the real state directory.

No flag, lock or retry was added. The only new structure is the temp-then-rename write that ruling 7 asked for.

## Checks run

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 475 passed, 0 failed.`
- `bash scripts/tests/test-at.sh`: `test-at: 457 passed, 0 failed` (the downstream-clone SKIPs are unchanged).
- `python3 scripts/build.py --check`: `build: ok`
- `python3 scripts/tests/test_codex_compat.py`: `OK`
- `test_sup_guard`, `test_sup_workers`, `test_run_watch`, `test_sup_digest`: all `OK`.
- Ad-hoc fence probes from a scratch script, covering every form in findings 3, 4 and 5b plus the allowed controls: all behaved as expected.

## Status: DONE_WITH_CONCERNS
## Summary: Findings 1-11 are fixed as ruled and all touched tests pass.
## Concerns:
- 5a: `sdk-cli` for `-p` comes from the CLI binary's text, not a live run.
- `codex exec` has no marker, so the 5b fence is the only guard for it.
- Notification dedupe does not apply to sessions without a run-guard directory (existing `at notify` behaviour).
- The plan text still names the `git config agents.hubRepo` marker; the orchestrator updates it.
## Files changed:
- /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/owner-grant.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh (restored to HEAD)
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
- /home/vi/work/repos/project_template/scripts/tests/test-at.sh
## Not checked: a live `claude -p` run to inspect the hook's environment; Codex's `UserPromptSubmit` payload; shellcheck (not installed).
Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/report-fix-1.md