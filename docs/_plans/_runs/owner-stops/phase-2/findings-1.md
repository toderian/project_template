# P2 fix round 1: merged findings

Sources: `review.md` (reviewer, FAIL), `review-security.md` (security auditor, FAIL). Merged by site.
H is `plugins/agents-core/hooks/coordinator-tools.sh`. Every item needs a test; a relaxation keeps a deny test
for its dangerous neighbour. Scoped tests only.

## Blocking

1. H:103 — `grep` reads any file. The hook takes the first positional as the pattern and also accepts `-e`;
   with `-e`, grep reads every positional as a file. Refused at the base, pass now:
   - `at version | grep /etc/passwd -e ''`
   - `at task status X | grep <home>/.env -e .`
   - `grep <home>/.creds/token -e . <run dir>/state.md`
   Fix: collect the operands and classify them after the loop, as `reads_own_results` in
   `lib/sup_guard.py:362` does: when `-e` (or `--regexp`, glued or `=` form) appears anywhere, every positional
   is a file and each must be inside an allowed zone; in a pipe after `at`, no file operand at all. Deny tests
   for the three calls.
2. `scripts/tests/test-at.sh:1351` asserts `exec -C $PEER_REPO --sandbox read-only`, and `peer.py:699` calls
   `Harness.run(writable=False)`, which no longer passes that flag. Run `bash scripts/tests/test-at.sh` first
   and report what fails. Then fix the assertion with item 3 (it must prove read-only, not a profile name), and
   the `scripts/tests/fixtures/fake-peer.py:4` docstring. Both files are now inside your fence.

## Important

3. `lib/task_run.py:487-500` — the reviewer sandbox can fail open.
   a. A Codex CLI that does not know permission profiles may ignore `default_permissions` and run with the
      owner's `sandbox_mode`. Probe profile support first, the way `task_blind._probe` does (reuse it, do not
      write a second probe); without support keep `--sandbox read-only` (the reviewer then has no scratch
      directory, as at the base).
   b. The fixed profile name `reviewer` can merge with a user or project `[permissions.reviewer.*]` table. Use
      a per-run random profile name and set `network.enabled=false`, as the blind profile does.
   c. `ignore_cleanup_errors` (:487) needs Python 3.10; other modules here run on 3.9. Drop it or guard it.
   d. `scripts/tests/fixtures/fake-harness.py:59` reports "read-only" for any profile named `reviewer`: make
      the fake require `":root"="read"` in the profile it is given (and no write entry outside the scratch
      directory), so `test_task_run.py:385` proves the property.
   e. Tests: profile path (argv carries the random profile, `:root` read, network off, scratch write), fallback
      path (probe fails: argv carries `--sandbox read-only`, no profile keys).
   f. `plugins/agents-core/skills/execute-plan/references/runtime-codex.md:149` still documents
      `--sandbox read-only`: change that line only (another lane edits this skill's other lines).
   If `npx` is on the machine, check one old CLI (no private data in the command): with a temporary
   `CODEX_HOME` whose config sets `sandbox_mode="danger-full-access"`, run
   `npx -y @openai/codex@0.147.0 debug prompt-input -c 'default_permissions="reviewer"' -c 'permissions.reviewer.filesystem={":root"="read"}' x`
   and report whether the filesystem is read-only. If it cannot run, say so under "Not checked"; the probe
   and fallback are required either way.
4. H:155 and H:218 — `at update # --check` passes: the hook sees `--check`, the shell drops the comment and
   installs. Refuse an unquoted word that starts with `#`. Deny test.
5. H:44-50 — `under` resolves the zone directory too, so a symlinked zone moves the fence: `memory` linked to
   the repository makes Write into code pass; `_runs/<ID>` linked to `<home>/.creds` makes Read of a token
   pass. Refuse a zone whose last component is a symlink, and a memory directory that resolves inside the
   checkout. Deny tests for both.
6. H:80 — a task-output link may reach any subagent transcript of the project. Narrow it to this session's
   own `${transcript%.jsonl}/subagents/` directory. Deny test with another session's transcript.
7. H:62 — `at run-guard arm /other/_runs/X/state.md` opens that directory for reading. Honour only run
   directories inside the session's repository (its checkout or a linked worktree of it). Deny test.

## Not in this round

- Whether Codex fires the hook for `request_user_input` and `request_user_input_async` stays unverified; keep
  the marker in the code.
