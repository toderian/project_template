## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01 Broken Access Control (grant forgery, fence bypass), A03 Injection (scope names to store path, notification text, systemMessage), A04 Insecure Design (repo-key, hub marker trust), A05 Misconfiguration (Codex hooks), A08 Integrity (store writes), A09 Logging/Failure paths (fail-open vs fail-closed), LLM06/Agentic excessive agency (self-grant)
## Findings:
1. [I] plugins/agents-core/hooks/block-dangerous-git.sh:289 — The `at grant` deny runs on the command after quoted spans are removed (`STRIPPED_COMMAND`), so a quoted name slips past it. I tested this: `"at" grant merge T-1`, `bash -c "at grant merge T-1"`, `python3 "$P/lib/at.py" grant merge T-1` and `echo grant merge T-1 | xargs at` all exit 0. So does `a\t grant ...`.
2. [I] plugins/agents-core/hooks/block-dangerous-git.sh:280 — The store-path check misses any command that builds the path or loads grants.py itself. Both `python3 -c "...import grants..."` (then `grants.record(...)`) and a split variable (`A=agents-template; G=grants; ...$A/$G...`) pass. I confirmed the split variable live: it got past this hook while its first form was blocked.
3. [I] plugins/agents-core/lib/grants.py:173 — The typed-grant filter can be forged by an agent-started turn that has no wrapper. In the owner's session, an agent can run `claude -p "allow merge T-1"` in the same repo. `AGENTS_NO_OWNER_INPUT` is unset there and the prompt has no `<`, so the grant is recorded. The fence lets that command through (exit 0, tested). An agent-created scheduled or cron prompt likely does the same. The `systemMessage` then goes to the child session, not the owner, so the only signal left is `notify_owner`, and that only works if a notify command is set.
4. [I] plugins/agents-core/lib/grants.py:293 — The hub marker `git config agents.hubRepo true` lives in the repo's `.git/config`. Agents can write it, and `git config agents.hubRepo true` passes the Bash hook (tested). Phase 2 merges hub PRs with no grant. So one config write by an agent turns a code repo into a "hub" and gets around the merge grant. The plan says this rule must fail closed.
5. [M] plugins/agents-core/lib/grants.py:151 — `record` writes one file per scope. If the 5 s `timeout` or an OSError hits partway through, earlier files are already written, and the hook still prints no `systemMessage` and sends no notification. The result is a silent partial grant. Write all temp files first, then rename them, or report what was written.
6. [M] plugins/agents-core/lib/grants.py:275 — `_code_elsewhere` trusts `state.md`, which agents write: a fake `code_repo:` line makes a docs-only PR in the ledger repo a hub PR. The plan's rule allows this, and the reach is limited to `docs/` and `.config/`. The owner should know `.config/` is included.

## Detail
- **Passes:**
  - **Scope names to store path:** `TASK`/`NAME` are ASCII-only, anchored with `\Z` and checked after `upper()`/`lower()`, so path traversal is not possible. The `_todos` glob uses only the validated name.
  - **Repo key:** sanitized basename plus sha1 of the resolved common dir. It is shared across worktrees and comes from the harness `.cwd`, not from the scope text.
  - **Notification:** `OUT` holds only fixed text and regex-checked scopes; `jq --arg` encodes it, and the title is cut to 200 chars. `status_lines` strips non-printable characters.
  - **Write tool:** `block-write-sensitive.sh` resolves symlinks with `realpath`. A Write through a symlinked `agents-template` dir was blocked (exit 2, tested).
  - **Fail open / fail closed:** the hook exits 0 on any jq, python, payload or store failure. `at grant` exits 1 on GrantError or OSError, an ImportError gives a non-zero traceback, and `check hub|owner-only` exits 1 with a reason.
  - **Session env:** `sup_guard.launcher_env`, `sup_workers.clean_env` and `run_watch` resume all set `AGENTS_NO_OWNER_INPUT=1`.
  - **Profile merge:** refused in both `record` and `from_prompt`.
- **Limit to state plainly:** the agent runs as the same uid as the store, so no PreToolUse denylist can fully stop a determined write, for example a script file run through `bash`. That is why findings 1-3 matter: the protection the plan relies on is "denied, or else visible right away". The cheap bypasses above break both halves.
- **Recommendations:**
  - (1) Match `at`/`at.py grant` on `NO_QUOTES` rather than `STRIPPED_COMMAND`. Also deny `import grants`/`from grants` in `python* -c`.
  - (2) Deny `claude -p`/`codex exec` whose command line holds a grant phrase. In the hook, record only from an interactive entry point; check whether the harness env or payload tells interactive and `-p` sessions apart.
  - (3) Read `agents.hubRepo` only from `--global` config or from the owner's grant store. Alternatively, fence `git config ... agents.hubRepo` in the Bash hook.
  - (4) In phase 2, have the merge gate notify the owner every time it uses a grant, so bypasses that remain get noticed.
- **Tests at risk:** none deleted or weakened. `test-hooks.sh` has no cases for the bypasses in findings 1-4.

## Summary: Store, parser and fail-open/closed are sound. The authorization boundary does not hold: the `at grant` and store fences are bypassed by quoting or `python3 -c`, an agent-started `claude -p` turn can forge a typed grant, and an agent can set the hub marker itself.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/review-security.md