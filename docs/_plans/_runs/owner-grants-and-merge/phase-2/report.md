## Test plan

| Phase 2 behaviour | Lowest layer that proves it | Test name(s) |
|---|---|---|
| Hub PR (owner marker), open and clean, no grant: merges and deletes the remote branch | `at pr` CLI with stubbed `gh` (test-at.sh) | "pr merge: a clean hub PR with no checks merges without a grant", "…the repo's merge method, pinned to the verified head", "…the remote branch is deleted", "…Merged: is written to state.md" |
| Hub PR with a conflict or a failed check: refused, `Merge pending:` written | test-at.sh | "a hub PR with a conflict is refused", "the hub refusal writes Merge pending:", "a hub PR with a failed check is refused" |
| Mixed ledger and code repo with no marker: treated as a code PR, refused without a grant | test-at.sh | "a mixed ledger and code repo with no marker is a code PR…" |
| Code PR with no grant: refused, `Merge pending:`, one notification; a repeat refusal sends none | test-at.sh | "a refused code PR exits 3", "…stacking hint", "…writes Merge pending:", "one notification per PR…", "the same refusal is written once" |
| `at pr stack <url>`: new branch at the PR head, its PR based on the PR's branch | test-at.sh | "pr stack: the new branch starts at…", "…uses the pending PR's branch as base", "…Stack: line", "never names the default branch" |
| Base squash-merged: `--rebase` moves the branch onto the default branch, then the lease push | test-at.sh | "pr stack --rebase: rebases…", "…sits on the new default branch", "…only next's own commit", "pr stack --push: the lease push meets the push hook…", "…a branch with no Stack: line is refused" |
| Owner merged the PR: `at pr status` writes `Merged:` | test-at.sh | "pr status: an owner merge writes Merged:", "…no longer counts", "…a PR still open is listed", "…exit 3 while a merge waits" |
| Code PR with grant, green CI, stamp and verify PASS: merged and owner notified | test-at.sh | "a code PR with every gate merges under the grant", "the code merge writes Merged:", "a granted code merge notifies the owner", "a patch-id stamp of the diff against the PR base counts" |
| Red, pending or no CI: refused | test-at.sh | "red CI", "pending CI", "a code PR with no checks", "unknown mergeable state" |
| Verify GAPS, missing or unreadable: refused | test-at.sh | "verify GAPS", "a missing verify", "an unreadable Verified: line", "a Verified: line older than the head" |
| PR not in `state.md`, or repo outside `Repos`: refused | test-at.sh | "a PR not in state.md", "a repo outside the run's repos" |
| No stamp under `peerRequired`: refused | test-at.sh | "a missing stamp under agents.peerRequired" |
| Fails closed when `gh` is missing or returns unparseable JSON | test-at.sh | "no gh is refused", "no gh exits 3", "unparseable gh JSON is refused", plus 2 usage/no-state cases |
| Raw `gh pr merge` in an armed run: denied; unarmed: untouched | hook payload (test-hooks.sh) | "merge fence: armed run denies: …" (6 forms), "unarmed…", "a run marked DONE…", "a supervised session…", "at pr merge stays allowed", "gh pr view…", "a grep for the words…", "a pipe into bash -c…", "a commit message…" |
| Seed allows the three `at pr` commands and keeps the `gh pr merge` ask rule | test-at.sh | "seed settings allow at pr merge\|stack\|status and keep the gh pr merge ask rule" |

There are no fixture files. The fixtures are built inline: a ledger checkout, a code checkout with a local bare origin, about 15 lines of `gh` stub and a `prj` JSON builder.

## What was built

- **New `plugins/agents-core/lib/pr_merge.py`** (442 lines). It holds `at pr merge | stack | status` and the gates. Grants are looked up under the ledger checkout's key, as Phase 1 ruled.
  - A granted code merge notifies the owner with `merged <url> under grant <scope>`.
  - A refusal appends `Merge pending:`, notifies under the key `merge-<sha1(url)>` with a fixed per-run session (so once per PR), and exits 3 with the stacking hint.
  - Any `gh` failure counts as a refusal. Merges pass `--match-head-commit`, and the remote branch is deleted with `gh api -X DELETE …/git/refs/heads/<branch>`. Local branches are never touched; a branch checked out in a worktree is named in the output.
- **`peer.py`**: new `stamp_ok(repo, sha, base)`. It mirrors `require_review`: a sha stamp, then a patch-id against the PR base, then a stamped first parent followed by `docs/tasks_manager/`-only commits. The diff-to-patch-id step is shared through `_diff_patch_id`, and the stamp format is unchanged.
- **`grants.py`**: new public `run_repos()`. `_code_elsewhere` is now built on it, with the same behaviour.
- **`at.py`**:
  - adds the `pr` subcommand, about 14 lines;
  - `MANAGED_PERMISSION_LISTS` now includes `"allow"`. Without it, `at init` would never write the seed's allow rules, because the seed goes through `merge_settings_json`.
- **Seed `settings.json`**: allows the three `at pr` commands; the `gh pr merge` ask rule stays.
- **`run-open.sh`**: new `run_guard_armed <session>`.
- **`block-dangerous-git.sh`**: the raw merge fence (`gh pr merge`, `gh api` on `/merge` or `/merges`, and the `mergePullRequest` and auto-merge mutations).
  - It applies only in an armed run (marker present, not DONE) or with `AGENTS_SUPERVISOR` set.
  - It skips a segment that starts with a text tool such as `grep` or `echo`. The first version denied my own `grep 'gh pr merge'` in this armed session.
  - If `run-open.sh` is missing, a marker file alone counts as armed (fail closed).
- **Docs**: `autonomy-levels.md` (a new Merges section; the exclusions now point to it), `git-discipline/SKILL.md`, `execute-plan/SKILL.md` (step 2 sentence and closeout paragraph; 423 lines, under 500), and `complete-task/SKILL.md` (new step 6a).
- `run-guard.sh` is unchanged: `at notify` is called directly from Python.

## Checks run

- `bash scripts/tests/test-at.sh`: `test-at: 516 passed, 0 failed`
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 503 passed, 0 failed.`
- `python3 scripts/build.py --check`: `build: ok`
- `python3 -m unittest scripts/tests/test_task_brief.py scripts/tests/test_sup_ask.py` (they import grants and peer): `Ran 39 tests … OK`
- `bash -n` on both changed shell files: ok. shellcheck is not installed.

## Concerns for the orchestrator

1. **`at task run-state check` will reject the new lines.** `task_brief.py` (`LEDGER_PREFIXES`, line 37) accepts only `Phase N:`, `Ruling:`, `Decision:`, `Interface:` and `Note:`. The plan's `PR:`, `Merge pending:`, `Merged:`, `Stack:` and `Verified:` lines will fail it. The fix is to add those prefixes there and in `execute-plan/references/run-state.md`. Both files are outside my scope fence.
2. **`Status: awaiting merge` is not a valid ledger status.** `sync_todo_ledgers.py` line 516 accepts only `open|in_progress|done|cancelled`. So `complete-task` step 6a keeps `Status: in_progress` and adds an `Awaiting merge: <urls>` log line instead. That is a deviation from the plan; adopting the plan's status needs a ledger script change outside scope.
3. **The force push is refused by the gate, as the brief asked.** `at pr stack --push` hands the exact `git push --force-with-lease=<branch>:<sha> origin <branch>` to `block-dangerous-git.sh`, and pushes only if the hook allows it. Today the hook refuses every `--force*`, so the command exits 3 and says so. The test proves the push goes through the gate, not that it lands. What the gate needs: an exception for `--force-with-lease=<branch>:<sha>` when `<branch>` is named in a `Stack:` line of this session's armed run, and is neither the default nor a protected branch. There is no config for this today.
4. **`at` never runs the checks.** `--rebase` only rebases and prints "run the checks, then `at pr stack --push`". Running a check command inside an allow-listed `at` call would run it unprompted and past the Bash hooks.
5. **A single-repo project can use merge grants.** With no `code_repo:` and no `Repos` row, the ledger checkout counts as the run's code repo. Without this, merge grants could never apply in such a project.
6. **Size.** About 800 changed lines (442 in the new module, 191 in tests), above the 550 target.

## Status: DONE_WITH_CONCERNS
## Summary: `at pr merge|stack|status` with fail-closed gates (new pr_merge.py), `peer.stamp_ok`, `run_guard_armed`, the raw merge fence, seed allow rules and docs; touched tests green.
## Concerns: (1) run-state validator rejects the new state.md lines (task_brief.py, out of scope); (2) `Status: awaiting merge` invalid in the ledger, so docs use in_progress plus an `Awaiting merge:` log line; (3) the lease push is refused by the push gate, which needs a stacked-branch exception; (4) checks are not run by `at`; (5) single-repo projects count the ledger as the code repo; (6) about 800 changed lines.
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py (new), /home/vi/work/repos/project_template/plugins/agents-core/lib/at.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/peer.py, /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/lib/run-open.sh, /home/vi/work/repos/project_template/plugins/agents-core/seed/settings.json, /home/vi/work/repos/project_template/plugins/agents-core/skills/git-discipline/references/autonomy-levels.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/git-discipline/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/SKILL.md, /home/vi/work/repos/project_template/plugins/agents-tasks/skills/complete-task/SKILL.md, /home/vi/work/repos/project_template/scripts/tests/test-at.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
## Not checked: the full `run-all.sh` suite (left to the orchestrator); shellcheck (not installed); real `gh` behaviour (always stubbed: `--match-head-commit`, the `gh api` DELETE path, `gh repo view` field names, and fork PRs reached only through `pull/N/head`); Codex payload `session_id` for the fence.
Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/report.md