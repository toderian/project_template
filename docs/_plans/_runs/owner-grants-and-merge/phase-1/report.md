## Test plan

| Behaviour (Phase 1 check) | Lowest layer | Test name(s) |
|---|---|---|
| Each phrase sent as a whole prompt writes the right file, prints a `systemMessage` and sends a notification | hook (test-hooks.sh) | `grant: allow merge prints the systemMessage`, `... writes the task file, by the owner, from chat`, `... is sent to the owner (Run GRANT)`, `grant: autonomy (any case and spacing) sets the level and keeps the merge`, `grant: revoke sets merge false` |
| A phrase with any other text in the prompt records nothing | hook | `grant: a phrase with other text ...`, `grant: a phrase inside a sentence ...`, `grant: one bad line among good ones ...` |
| A `<task-notification>` or teammate wrapper records nothing | hook | `grant: a <task-notification> wrapper ...`, `grant: a teammate tag ...` |
| `AGENTS_NO_OWNER_INPUT=1` or `AGENTS_SUPERVISOR` set records nothing | hook | `grant: AGENTS_NO_OWNER_INPUT=1 ...`, `grant: AGENTS_SUPERVISOR set ...` |
| A scope from another repo records nothing | hook | `grant: a task of another repo records nothing` |
| `revoke` sets merge false; a profile merge grant is refused | hook + CLI (test-at.sh) | `grant: revoke sets merge false`, `grant: a merge on a profile is no phrase`, `a profile merge grant is refused`, `... exits 1` |
| A task inherits from its pack, and the task's own file overrides | CLI | `a task inherits merge and level from its pack`, `the task's own file overrides the pack`, `another task of the pack keeps the pack grant` |
| `owner_only_match`: a whole item matches; a substring or the generic item without `data-loss:` does not | CLI `at grant check owner-only` | the seven `owner-only: ...` asserts |
| `is_hub` cases: marker, ledger repo with docs-only PR, the same repo with a code PR, mixed repo, single repo | CLI `at grant check hub` | the eight `is_hub: ...` / `check hub: ...` asserts |
| Agent Bash `at grant` is denied; `Write` to the store is denied | hook | the seven `fence: ...` cases |
| The generated `hooks.codex.json` has `UserPromptSubmit` and no `Notification` | build unit (test_codex_compat.py) | `test_codex_hooks_keep_user_prompt_submit_and_drop_notification` |
| The hook fails open (no `jq`, unwritable directory, bad payload) and records nothing | hook | `grant: no jq ...`, `grant: a bad payload ...`, `grant: an unwritable store dir ...`, `grant: ... and records nothing` |

Tests beyond the plan, one line each:
- Lifetime (step 5): `an archived task's grant is no longer in force`, `a closed pack's grant ends`.
- Status printers (step 5): `at run-guard status prints the grants in force`, `at sup status prints the grants in force`, `at grant show lists ...`.
- The CLI fails closed: `on a task that is not open exits 1`, `outside a git checkout exits 1`, `without a scope is a usage error`, `an unreadable state file fails closed`.
- `supervisor workers and supervisor sessions get AGENTS_NO_OWNER_INPUT=1`: a one-line guard on the env change.

Fixtures: no files. Each test builds its git repos inline in its temporary directory (a few lines each).

## What was built

- **Store (`plugins/agents-core/lib/grants.py`, new):**
  - Path: `${XDG_STATE_HOME:-~/.local/state}/agents-template/grants/<repo-key>/<kind>-<name>.json`.
  - Each record holds `merge` as true, false or null (null means this scope did not set it), plus `level`, `by`, `how`, `line` and `ts`.
  - Lookup is task over pack over profile, field by field. A profile never grants a merge.
- **Phrase parser:** `from_prompt` applies the D1a filters and writes all of a prompt's changes or none.
- **Shared matchers:** `is_hub(repo, pr_files, state)` and `owner_only_match(reason, line)`.
- **`at grant` (`at.py`):**
  - Writes: `merge|revoke <scope>` and `level <lvl> <scope>`.
  - Reads: `show [<TASK-ID>]`, `check hub --repo DIR [--state F]...` (changed files on stdin), `check owner-only --reason R --line L`.
  - Every refusal exits 1 and names what is missing. Usage errors exit 2.
  - Grants in force are now printed by `at run-guard status` (at.py) and `at sup status` (`sup_digest.cmd_status`).
- **Hook (`hooks/owner-grant.sh`, new):** a `UserPromptSubmit` hook, added to `hooks.json`.
  - It prints `{"systemMessage": ...}` and sends a detached `at notify` titled `Run GRANT: …`.
  - It fails open on every error.
  - `GRANT` was added to the kinds `notify_owner` accepts in `run-guard.sh`; nothing else in that file changed.
- **Codex build:** `scripts/build.py` now keeps only these hook events for Codex: `PreToolUse`, `PostToolUse`, `SessionStart`, `UserPromptSubmit`, `Stop`, `SubagentStop`. The only change in the regenerated `hooks.codex.json` is the new `UserPromptSubmit` entry.
- **Fences:**
  - `block-write-sensitive.sh` denies `Write`/`Edit` under `agents-template/grants/`.
  - `block-dangerous-git.sh` denies the write subcommands of `at grant` (including `at.py grant`), any command naming the store path, and running `grants.py` with python.
- **`AGENTS_NO_OWNER_INPUT=1`** is set in:
  - `sup_workers.clean_env`, which covers headless workers, wakes, ticks and topic sessions;
  - `sup_guard.launcher_env`;
  - the restart env in `run_watch`.

  Background workers get `AGENTS_SUPERVISOR` through `--settings`, which the hook treats the same way, so `SUP_ENV` and `bg_env_flags` were left alone and `test_sup_workers`' exact-env assert still holds.

## Checks run

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 459 passed, 0 failed.`
- `bash scripts/tests/test-at.sh`: `test-at: 452 passed, 0 failed` (downstream-clone SKIPs as before).
- `python3 scripts/tests/test_codex_compat.py`: `Ran 10 tests ... OK`.
- `python3 scripts/build.py --check`: `build: ok`.
- Unit tests of the other touched lib files: `test_sup_guard`, `test_sup_workers`, `test_run_watch` and `test_sup_digest` all OK.
- `bash -n owner-grant.sh`: OK. shellcheck is not installed.

## For the reviewer

- **No repo-key helper existed.** I searched lib/ and found no per-repo key. The run guard is keyed by session and the supervisor by profile. I added `grants.repo_key`: the git common directory's name plus 12 hex characters of its sha1, so worktrees share grants.
- **How "a scope for another repo" is read.** The key always comes from the payload `cwd`, never from the prompt. A scope is accepted only when it belongs to that repo:
  - a task must be open in `docs/tasks_manager/_todos/`;
  - a pack or profile must belong to a supervisor profile whose `hub` has the same key.

  The same check ends a grant when its task is archived or its pack is closed. One limit follows: a repo without a task ledger cannot take task grants.
- **`owner_only_match` details.** It also accepts `<item>: details`, which is still a whole item and not a substring. A `data-loss:` reason matches only when the generic item is on the line.
- **`at grant show|check` stay allowed to agents.** They are read-only. Every other `at grant` from agent Bash is denied.
- **The fence is live in this checkout.** A `git commit -m "..."` whose quoted message contains the literal store path `agents-template/grants` or `python… grants.py` will be refused, because those patterns match with the quotes removed. Heredoc messages and messages that only name `at grant` pass.
- **Size.** About 620 changed lines (grants.py 315, the hook 35, tests about 143), over the target of about 450.

## Status: DONE_WITH_CONCERNS
## Summary: Phase 1 is built: the grant store, phrase parser and shared matchers, `at grant`, the UserPromptSubmit hook, the Codex event allowlist, the fences, and `AGENTS_NO_OWNER_INPUT=1` in sessions the supervisor and watchdog start. All the touched tests pass.
## Concerns:
- A repo-key helper did not exist, so I added a new one. The scope rule (task open in `_todos`; pack or profile tied to a supervisor hub) is my reading of "a scope for another repo key"; please confirm it.
- About 620 changed lines against a target of about 450.
- A `-m` commit message containing the literal store path or `python… grants.py` is now blocked; use a heredoc message.
- The `clean_env` change also reaches topic sessions in `sup_topics`, which is the safe side.
## Files changed:
- /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py (new)
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/owner-grant.sh (new)
- /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/sup_digest.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/sup_workers.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/sup_guard.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/run_watch.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/hooks.json
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/hooks.codex.json (generated)
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-write-sensitive.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh
- /home/vi/work/repos/project_template/scripts/build.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
- /home/vi/work/repos/project_template/scripts/tests/test-at.sh
- /home/vi/work/repos/project_template/scripts/tests/test_codex_compat.py
## Not checked:
- The full suite (`run-all.sh`) and `claude plugin validate`: left to the orchestrator.
- Codex's real handling of a `systemMessage` from a UserPromptSubmit hook: not tested live.
- shellcheck: not installed.
- The `run_watch` env line has no test of its own, because the restart path spawns `claude`.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/report.md