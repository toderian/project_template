## Status: DONE_WITH_CONCERNS
Report: docs/_plans/_runs/owner-grants-and-merge/architecture-review.md
## Verdict: REVISE

| Axis | Score | Delta | Evidence |
|---|---|---|---|
| Assumption audit | 1 | — | Two hook claims are false (Codex `UserPromptSubmit` and the build filter, below). The `<pasted_content>` skip does not match the docs: they say pasted text "arrives expanded in place". |
| Scope creep | 3 | — | Each phase traces back to a logged loss (3.6 h, 41.6 h, 5.1 h). The supervisor `full` level adds nothing over `decide` plus a merge grant, because the worker already merges at closeout (Phase 3). |
| Existing solutions | 2 | — | The hub test ignores the profile `hub` key that `sup.py:4` already uses. The owner-only route ignores the chat token gate (`sup_guard.py` CHAT_COMMANDS). Stamps are read only in bash (`block-dangerous-git.sh` require_review); `peer.py` only writes them. |
| Minimalism | 2 | — | Phase 4 needs a tick allowlist that changes with the grant, but `sup_guard` tables are static. The `owner-only` matcher would exist twice, in bash (Phase 2) and Python (Phase 4). Phase 2 step 3 copies chat grants into file lines, beside the store. |
| Uncertainty | 2 | — | A misdetected hub fails open (opt-out `agents.hubAutoMerge false`), against the "merge gate fails closed" rule. The risk list misses grant forgery through turns the owner never typed. |
| **Composite** | **2.0** | — | One axis at 1, so REVISE. |

Issues (evidence):
- The Claude Code hook docs say `UserPromptSubmit` "don't fire only on prompts you type". It also fires on background subagent reports, messages from other sessions, and `/loop` or scheduled tasks. The plan's hook covers "any session", so it also runs in headless sessions:
  - workers start with `claude -p <text>` and wake with `--resume <session> <text>` (`sup_workers.py:340,1040,1223`), and that text holds the tick's answers;
  - the watchdog resumes with `claude --resume -p` (`run_watch.py:533`).
  So a tick answer or a subagent report holding `allow merge X` on its own line becomes a grant. That breaks D1.
- Codex docs list `UserPromptSubmit` and `PermissionRequest`, and no `Notification`. `render_codex_hooks` (`build.py:68-71`) only renames text and drops no event. So Phase 6 would copy `Notification` into `hooks.codex.json`, and Codex would get the new `UserPromptSubmit` hook anyway.
- Phase 2 checks need Phase 3 first: telling a hub PR from a code PR, the `at pr merge` hint, and "a code-repo PR the gate refused". So Phase 2 cannot be committed on its own, and the Order section misses this dependency.
- `at pr merge` cannot reuse the stamp check as it stands:
  - no Python reader exists;
  - stamps live in the local `<git-common-dir>`, so the PR head must be in the `code_repo` checkout;
  - the patch-id base is the protected branch, not the PR base.
  The "verify passed" gate (D3) names no evidence line, and "no checks" is not defined for code PRs.
- `at sup autonomy` appears only in Phase 1 step 3 and is never defined. The store has no `profile` scope file, yet Phase 4 looks up the level "task over pack over profile".
- `block-dangerous-git.sh` cannot yet tell whether a run is armed. Phase 3's fence needs a lookup of the run-guard marker by `session_id`.
- Smaller gaps:
  - The `owner-only:` match is easy to game: `BLOCKED owner-only: anything that loses data` matches the default line.
  - Grant files written by `owner-grant.sh` are not tied to the session's own repo key.

## Status: DONE_WITH_CONCERNS
## Architecture verdict: REVISE
## Blocking findings: 4
- `UserPromptSubmit` also fires on prompts the owner never typed (supervisor wake and tick text, `-p` workers, watchdog resume, subagent reports, other sessions), so an agent can forge a grant.
- The Codex claim is wrong: Codex has `UserPromptSubmit` but no `Notification`, and `build.py` copies every event into `hooks.codex.json` unfiltered.
- Hub detection fails open (merges unless the repo opts out), against the fail-closed merge rule.
- Phase 2 depends on Phase 3 (hub-vs-code test, `at pr merge`), so the phases are not separately committable and the Order section is wrong.
## Required plan changes:
- `owner-grant.sh` records nothing when `AGENTS_SUPERVISOR`/`AGENTS_SUP_TASK` or a run_watch resume is set, or when the prompt is a non-typed turn (task-notification or teammate wrapper). It confirms through JSON `systemMessage` plus `notify_owner`, so the owner sees a forged grant. Add tests for the wake, `-p` and subagent-report payloads.
- Replace the `<pasted_content>` skip with a rule that matches the documented payload (pasted text expanded in place).
- Fix the Codex constraint. Add an event allowlist to `render_codex_hooks` that drops `Notification`, with a `build --check` test. Either keep or drop `UserPromptSubmit` for Codex, and say which.
- Hub check fails closed: an explicit marker (profile `hub` key or `agents.hubRepo`), or a PR diff limited to `docs/tasks_manager/`. Otherwise the PR is a code PR.
- Put the hub-vs-code check and the `owner-only` matcher in `grants.py`, once. `run-guard.sh` calls it with a timeout and fails open. Move Phase 3 before Phase 2, or move the check into Phase 1, and correct the Order section.
- Phase 2 lets `merge:` through only when `at pr merge` recorded a refusal for that PR (for example a `Merge refused:` line in `state.md`). The bash side then never needs hub logic.
- Name the stamp reader for `at pr merge`: a Python version of require_review in `peer.py` that checks the stamp in `code_repo` against the PR base. Name the verify evidence line, and say what "no checks" means for code PRs.
- Add `at pr merge` to the tick table always, since the gate enforces the grant. Drop the allowlist that changes with the grant. Write down what `full` adds over `decide`, or note that it is the same.
- Define or remove `at sup autonomy`. Add the profile scope to the store layout. Specify how `block-dangerous-git.sh` detects an armed run.
- Add to Risks: the `owner-only:` match is easy to game, and the agent writes the `Owner only:` line itself. Drop Phase 2 step 3, or keep it with a stated reason, since the store already records chat grants.

Sources: [Claude Code hooks](https://code.claude.com/docs/en/hooks), [Codex hooks](https://developers.openai.com/codex/hooks), [`!` bash mode bypasses hooks](https://claudeissues.com/issue/19256-feature-request-allow-disabling-or-intercepting-bash-mode-prefix-commands)