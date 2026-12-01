## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:0 M:4)
1. [M] plugins/agents-core/hooks/owner-grant.sh:30-35: the hook copies the `at notify` call instead of calling `notify_owner GRANT`. Nothing passes `GRANT` to it, so the new case at run-guard.sh:107 is dead. The copy also drops `--event`/`--session`, so a repeated grant notifies again. The brief allowed a helper, and the notification is sent and tested.
2. [M] plugins/agents-core/hooks/tests/test-hooks.sh: through the hook, only `allow merge GRT-001` is checked for both the systemMessage and the notification. No typed `pack NAME` or `autonomy … profile NAME` prompt goes through the hook; those scopes are tested only through the CLI. "Each phrase" is only partly covered.
3. [M] plugins/agents-core/lib/at.py (build_parser): `sub.add_parser("peer",help=` lost its space. This edit is outside the scope fence and only cosmetic.
4. [M] plugins/agents-core/lib/grants.py:105-115 (check_scope): the "another repo key" reading carries a constraint into Phase 2. If the session cwd is a code repo whose ledger is in the hub, `allow merge X-1` records nothing and gives no feedback. The Phase 2 merge gate must look up grants under the ledger repo's key, not the PR repo's.
## Evidence
- Step 1 (store): checked. The path and per-scope files are as specified (grants.py:39, 140-160). Writes are atomic (temp file plus `os.replace`), mode 0700. A profile merge is refused (grants.py:134). Lookup goes task, then pack, then profile, field by field (`effective`). `merge: null` is a defensible "not set here" for field-wise lookup.
- Step 2 and D1a filters: all four hold in `from_prompt`:
  - the whole trimmed prompt must be phrases, and one bad line means nothing is recorded;
  - any `<` rejects the prompt;
  - `AGENTS_NO_OWNER_INPUT`, `AGENTS_SUPERVISOR` or `AGENTS_SUP_TASK` rejects it;
  - the repo key comes from the payload `.cwd`.
  The hook prints `{"systemMessage": …}`; tested at test-hooks.sh.
- Step 3: `at grant merge|revoke|level <lvl> <scope>` is built (at.py `cmd_grant`). Refusals exit 1 and name what is missing; usage errors exit 2; both tested.
- Step 4: `is_hub` and `owner_only_match` follow the Constraints rule; `at grant check hub|owner-only` exposes them. The 7 owner-only asserts and 8 hub asserts cover every listed case, plus the marker and the supervisor hub. A missing `--state` file exits 1 (fail closed).
- Step 5: an archived task or a closed pack drops out of force (tested). `at run-guard status` and `at sup status` print the grants in force with the owner line (tested).
- Step 6: Write/Edit under `agents-template/grants` is denied. Agent Bash `at grant` writes, the store path and `python grants.py` are denied; all tested. `show|check` stay open as read-only, which matches the brief's later use of `check`.
  - I confirmed `bash -c 'at grant merge X'` passes. Existing fences behave the same for `bash -c 'git push --force'`, and the plan's Risks accept shell tricks.
- Codex rule: `CODEX_HOOK_EVENTS` allowlist in build.py; `build --check` reports ok; test_codex_compat passes, including the new test that pins the generated file.
- `AGENTS_NO_OWNER_INPUT`: set in clean_env, launcher_env and the run_watch restart. Bg workers do not get it, because `--settings` replaces the launch env. They get a non-empty `AGENTS_SUPERVISOR` from `clean_env(AGENTS_SUPERVISOR=profile, …)` (sup_workers.py:1340, then bg_env_flags), which the hook treats the same.
- Fail open: tested with no jq, a bad payload and an unwritable store; the OSError from record exits through `|| exit 0`.
- Repo key: grep found no repo-key helper in lib/ before this change, so adding `grants.repo_key` (keyed on the git common dir, shared by worktrees) is justified.
- Reading of "a scope for another repo key": it matches the plan. The plan ties the key to `.cwd` and leaves a scope's repo undefined. Requiring an open task in that checkout's `_todos`, or a pack/profile whose supervisor hub has the same key, is the strictest consistent reading, and it also gives the step 5 lifetime check. See finding 4 for the consequence.
- No downstream names found in the diff. Stdlib, bash and jq only.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/review-spec.md