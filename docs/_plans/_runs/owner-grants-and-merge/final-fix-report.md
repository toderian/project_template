## Test plan

| # | Behaviour | Lowest layer | Test name(s) |
|---|---|---|---|
| 1 | Hub decision is made again at the head that merges | test-at.sh (CLI, gh stubbed) | `pr merge: a docs-only ledger PR with the code elsewhere merges as hub` (control); `… whose new head adds a file outside docs/ during the wait is a code PR`; `… and meets the code gates`; `… and is never merged` |
| 2 | A task-file Verification PASS counts only if it is newer than the head | test-at.sh | `pr merge: a task-file PASS older than the head commit is refused`; `pr merge: a Verification entry with a date and no time does not count` |
| 3 | A variable as the command word is denied only next to a merge word | test-hooks.sh | `merge fence: armed run denies a variable command next to a merge word: …` (4 cases); `merge fence: the variable-command denial names its rule`; `merge fence: stays allowed in an armed run (variable command, no merge word): …` (6 cases: ORCH_A, ORCH_B, `$VIRTUAL_ENV` python, grep `\|` + `${AT}`, grep `\|"\$GA_CODE"`, `$X <run path>`) |
| 4 | run_watch tries a failing once-only notice at most 3 times | test_run_watch.py | `test_a_notify_command_that_delivers_then_fails_is_tried_at_most_3_times` |
| 5 | `at grant hub` warns when the repo tracks code | test-at.sh | `at grant hub on a repo with code still records the mark`; `at grant hub warns when the repo tracks files outside docs/ and .config/`; `… and exits 0` |
| 6 | A revoked merge does not make the run strict | test-hooks.sh | `typed: after a revoked merge, BLOCKED owner: x stops as today` |
| 7 | A kind-unknown refusal of a code repo's PR writes `Merge pending:` and notifies once | test-at.sh | `pr merge: a gh failure on a code repo's PR is a code refusal`, `… writes Merge pending: with branch -`, `… notifies once, keyed by the url`, `… and writes the line once`; the ledger repo stays unknown: `… stays kind unknown`, `… writes no Merge pending:`, `… sends no notice` |
| 8 | run-guard checks in the same order as sup_ask | test-hooks.sh | `typed: an Owner only: item starting with merge lets that stop through`; `typed: ... a merge word that is no item of the line is still a merge` |
| 9 | A graphql `query=` built from a variable is denied | test-hooks.sh | `merge fence: armed run denies a built graphql query: …` (5 cases); `merge fence: stays allowed …: gh api graphql -F query=@q.graphql -f owner=$O`, `… -f query='{ viewer { login } }'` |
| 10 | Only the exact `git remote set-head <name> --auto/-a` passes | test-hooks.sh | `trust inputs: armed run denies: git remote set-head origin --auto --no-auto main`, `… -a main`, `… --auto origin`; `trust inputs: stays allowed …: git -C /x remote set-head origin --auto`, `cd x && git remote set-head origin -a` |

No new fixture files. One fixture changed: the PRT-001 Verification heading now carries a time (`2026-12-01T12:00:00Z`), so the code PRs that should merge still do.

## Fix items

1. **Done.** In `pr_merge.merge_gated`, a local `kind(pr)` decides hub or code from each view. It runs again after every view in the wait loop, and `seen["branch"]` follows the new view. The loop stops as soon as the PR stops being hub, so every code gate applies.
   - Deviation: the test uses a rule-2 hub PR (docs-only, ledger repo, code elsewhere) instead of the marked `5.next`. Under the owner's marker every PR of the repo is hub whatever its files, by design (item 5 warns about that). So `5.next` with `src/x.py` would still be hub, and the test would prove nothing.
   - The new test fails on the old code: there `hub` stays True and the PR merges.
2. **Done.** `verified()` now reads the time from `### <date>T<time>[offset] - Verification`. A time without an offset counts as local time, which matches the task-ledger example `2026-04-15T14:30:00`. A PASS counts only when that time is newer than the head commit. A date with no time, or no head commit date, is refused. The state.md path is unchanged.
3. **Done.** A variable command word is now a separate rule (`VAR_CMD_HIT`). It fires only when that same segment holds `merge`, `pr`, `api`, `graphql` or `gh` as a whole word, so a word inside `owner-grants-and-merge` does not count. `{` now also counts as a leading character. The rule has its own message: "a command run from a variable next to a merge word (merge, pr, api, graphql, gh)…". The other variable rule (`pr merge`, `/merg`, `gh api.*merg`) is unchanged.
   - **Which rule denied the two commands: not reproduced.** Fed as written in the findings, neither command is denied by the current `block-dangerous-git.sh`, `block-dangerous-bash.sh` or `context-guard.sh pre`, nor by the git hook at 0e8d7d8, d787b56, 1fd8904, 0ad8c45 or 26178d4 (armed session in every case). So the strings in the findings are not exactly what was denied.
   - The rule that does deny this kind of command is the old `^[[:space:](]*\$…` branch of the variable check. `GRANT_TEXT` drops quotes and backslashes, then splits on `;&|`. So a `|` inside quotes (sed `s/^| 3 |`, grep `\|`) starts a new segment, and that segment can begin with `$VAR`.
   - This session hit it live: `grep -n 'GA_CODE=\|"\$GA_CODE"' …` was denied. That command is now one of the passing tests.
   - Every earlier forgery test still passes: `$g pr merge`, `${g} api -X PUT`, bash -c, quoting.
4. **Done.** `Watcher.send` counts failed once-only sends per event in `self.failed`. On the 3rd failure it marks the event sent, saves the record and logs `notify <event>: failed 3 times; marked sent, not tried again`. Events with `once=False` are unchanged. The count lives in memory, per watcher, and is marked with a `simplicity:` comment.
5. **Done.** `grants.set_hub` still writes the mark. When `git ls-files` shows files outside `docs/` and `.config/`, it adds a warning with the file count, up to 3 example paths, and "every PR of <repo> now merges without a merge grant… run `at grant unhub <root>`". One sentence added under Merges in `autonomy-levels.md`.
6. **Done.** `strict_scan` now matches `^grant [^:]*: merge allowed;` or `; level (strict|decide|full)` in the `at grant show <ID>` output. The text format is fixed, so `--json` was not needed and `at.py` is untouched.
7. **Done.** When `seen["hub"]` is None at refusal time, the new `kind_before_view(run, url)` decides from the URL alone:
   - a repo the owner marked is hub;
   - the ledger checkout's own origin repo stays unknown, because a docs-only hub PR may live there;
   - any other repo is a code PR, so it gets `Merge pending: <url> - <gate>` and one notice keyed by the URL.

   `Run.pending` also keeps `-`-branch lines for unmerged PR URLs. This stops the same line being written twice and lets `at pr status` see them. `parse_pending` is unchanged, so stack hints never get `-`. When the branch is `-`, the refusal hint says "the PR branch".
   - The old test that asserted "kind unknown, no line, no notice" for `$CODE/30` is replaced. That behaviour is exactly what this item changes.
8. **Done.** run-guard now checks in sup_ask's order:
   1. `code-repo merge` sends the stop back as a merge;
   2. otherwise `scan_run`, and in a strict run a matched owner-only item lets the stop through (the `data-loss:` item and the `Owner only:` line items are both checked in `owner_only_stop`);
   3. then a leading merge word (except "merge conflict");
   4. then a PR URL;
   5. then a strict send-back.
9. **Done.** When the text holds `gh … api` and `graphql`, a small stdlib `python3` script splits `NO_HEREDOC` with `shlex` (quoting kept). It sets `MERGE_HIT` when a `-f`/`-F`/`--field`/`--raw-field` field has `$` or a backtick in its key, or in its value when the key is `query`. Text `shlex` cannot split, or no `python3`, counts as a hit.
   - The first test case is the one-word form `query="mutation{${m}PullRequest(…)}"`. I checked it: the hook at 26178d4 lets it through (rc=0) and the new hook denies it (rc=2). The spaced form was already caught by `api_path_built`.
10. **Done.** The set-head allow rule is now anchored to the whole segment: `^\s*<git prefix>remote set-head <name> (--auto|-a)\s*$`.

## Checks

- `bash plugins/agents-core/hooks/tests/test-hooks.sh` (final run): `Summary: 663 passed, 0 failed.` rc=0 (was 637).
- `bash scripts/tests/test-at.sh`: `test-at: 603 passed, 0 failed` rc=0 (was 588).
- `python3 -m unittest test_run_watch`: `Ran 45 tests in 46.460s OK`.
- `python3 scripts/build.py --check`: `build: ok`.
- Old against new hook on the same inputs (scratchpad `probe.sh`): `--auto --no-auto main` 0→2; `-F "query=$Q"` 0→2; one-word built mutation 0→2; grep `\|"\$GA_CODE"` 2→0.
- `run-all.sh` not run, as instructed. shellcheck is not installed.

## Status: DONE_WITH_CONCERNS
## Summary: All 10 fix items are done with tests. test-hooks 663/0, test-at 603/0, test_run_watch 45 OK.
## Concerns:
- Item 3: the exact rule that denied the two orchestrator commands could not be reproduced from the strings in the findings. The reason above is the `|`-in-quotes segment split, which this session also hit. Both commands are now pinned as passing tests.
- Item 5: following the finding literally, the warning also fires for a hub that tracks root files such as `README.md`, `AGENTS.md` or `.gitignore`. The example paths let the owner judge. If that is too noisy, skip top-level files.
- Item 9: per the ruling, any `$` in a graphql `query=` value is denied in an armed run. That includes single-quoted GraphQL variables (`query($o: String!)`), so a legitimate parameterised query is denied there. `-F query=@file` stays allowed (same-uid script residual).
- Item 1: the test uses rule 2, not the marker (reason above).
- Item 7: a kind-unknown refusal in the ledger checkout's own repo still writes nothing (it may be a docs-only hub PR). Only other repos count as code PRs.
## Files changed:
- /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/grants.py
- /home/vi/work/repos/project_template/plugins/agents-core/lib/run_watch.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/run-guard.sh
- /home/vi/work/repos/project_template/plugins/agents-core/skills/git-discipline/references/autonomy-levels.md
- /home/vi/work/repos/project_template/scripts/tests/test-at.sh
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh
- /home/vi/work/repos/project_template/scripts/tests/test_run_watch.py
## Not checked:
- `run-all.sh` and the live tests were not run (left for the pre-commit run).
- No shellcheck (not installed).
- `fromisoformat` with a `+0200` offset (no colon) needs Python 3.11 or newer; tested on 3.12 only. On older Python such a heading reads as "no time" (fails closed).
- The sup_ask side of item 8 is only covered by the existing `lv_esc 'merge conflicts in the schema…'` test; no new test was added there.

Report: docs/_plans/_runs/owner-grants-and-merge/final-fix-report.md