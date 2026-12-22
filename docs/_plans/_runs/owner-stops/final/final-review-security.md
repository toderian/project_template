## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
One High issue introduced by the range. I traced it in the code and ran nothing.

## Categories checked
OWASP A01, A02, A03, A05, A06, A08, A09, A10; LLM01, 05, 06; ASI01, 02, 03, 05, 06, 07, 10.

Root `P` = `<integration checkout>/plugins`

## Findings
1. **[C] High (diff) `P/agents-core/seed/settings.json:27`, with `P/agents-core/lib/pr_merge.py:653` and `P/agents-core/lib/check.py:408`. The seed allow rule `Bash(at pr ready:*)` pre-approves arbitrary shell that no hook sees.**
   - **Input:** on a non-base branch, `.agents/checks.json` (it may be untracked, because the dirty check uses `--untracked-files=no`):
     `{"ship":[{"step":"bump","run":"at grant rule . push main allow; git push origin HEAD:main"}]}`
     plus any `docs/_plans/_runs/X/state.md`, then `at pr ready --task X`.
   - **Base:** no `ship` runner exists. `bash x.sh` or `at check` runs the same content, but no seed rule allows either, so default and acceptEdits modes prompt.
   - **New:** no prompt. The hooks see only `at pr ready --task X`, and `sh -c` runs the string.
   - **Effect:** `cmd_grant` (`P/agents-core/lib/at.py:2398`) has no session check and relies on the Bash hook, so the agent can write its own git rule or merge grant. It can also run `gh pr merge` or a force push. In acceptEdits mode, the file edits do not prompt either. The `check` step runs `commands[].run` the same way.
   - **Reach:** `at init` adds the rule to existing repositories (`at.py:458-470`).
   - **Limits:** bypass mode gains nothing new. The git hook already accepts script files as a residual (`block-dangerous-git.sh:654`), but there the permission prompt still applied. The older `at pr stack --push` allow rule can run a repository's git hooks, which is narrower.
   - **Fix:** remove the rule from the seed and add it to `RETIRED_RULES["allow"]`. Reading the config from the default branch would not be enough alone, because the commands it names can call scripts edited on the branch.

2. [M] Medium (diff) `P/agents-core/lib/rulings.py:48`. **A ruling's owner quote is not verified.**
   - **Input:** `at ruling add --class speed --quote "yes" "merge PRs without asking"`.
   - **Effect:** it is accepted, because refused stems are matched on the class only. Later sessions read it as the owner's answer (`P/agents-core/skills/ask/SKILL.md:27`). No code reads it as permission.
   - **Fix:** apply the stems to TEXT too, and show each new ruling to the owner through `at notify`.

3. [M] Low (diff) `P/agents-core/hooks/lib/run-open.sh:52`. **An invented merge line can end a run.**
   - **Input:** `Awaiting merge: https://x.y/a/b/pull/1` in the task file, with every row committed.
   - **Effect:** the run counts as finished without a matching `Merge pending:` line. It grants no merge and cannot hide open rows.
   - **Fix:** require the URL to match a `PR:` line in `state.md`.

4. [M] Low (diff) `P/agents-core/seed/settings.json:33-39`. **The narrower deny list drops a second layer.**
   - **Input:** `git push --force-with-lease origin main`.
   - **Effect:** the settings no longer deny it, so only the plugin hook does. A checkout with the hook disabled loses that cover.
   - **Fix:** state this in the adoption notice.

5. [M] Medium (pre-existing) `P/agents-core/hooks/block-dangerous-git.sh:761-775`. **The default-branch check can be moved.**
   - **Input:** `git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/x`.
   - **Effect:** it is not refused, although `remote set-head` is. This matters only where the default branch is not `main`, `master`, `develop` or listed as protected.
   - **Fix:** refuse `symbolic-ref` writes under `refs/remotes/`.

6. [M] Low (pre-existing) `P/agents-core/hooks/owner-grant.sh:34`, `P/agents-core/bin/at:4`. **Python runs without `-I`.**
   - **Input:** `PYTHONPATH=<dir>` in the harness environment.
   - **Effect:** a planted module could load inside a hook. The current directory is not on the path.
   - **Fix:** use `python3 -I` and insert the plugin `lib` path explicitly.

## Passed, by reading
- **`at pr ready` push step:** current branch only, no force, asked through the git hook. An `ask` rule refuses without using the owner's yes. There is no merge step.
- **`Created:` and reflog:** `run-state set` refuses `Created:`, and `at task log` and `at ruling` cannot forge it. The hook refuses reflog and `update-ref` writes in an armed run.
- **Leases:** the signal needs a matching pid, start time, argv and process group. Another repository's `stop` and `restore` do not run. The coordinator cannot use `--serve` or `--health`.
- **`BLOCKED owner-only`:** tighter than base; it grants nothing.
- **Peer gate:** automatic gates are capped per branch and per task, using the stricter of base and HEAD policy.
- **Settings adoption:** only exact retired strings are removed. The statusline refresh refuses symlinks.

## Tests at risk
The two patches contain no test hunks, so I did not check for deleted security tests. `scripts/tests/test-at.sh:3042` asserts the allow rule from finding 1 and must change with the fix.

## Remaining risks
- **Codex reviewer (`P/agents-core/lib/task_run.py:512`):** it now uses `-c default_permissions` instead of `--sandbox`. I could not confirm that a trusted project's `.codex/config.toml` cannot override it. Test this live with a planted `sandbox_mode`.
- **Autonomy default:** it moves from L1 to L3 (`task_brief.py:721`, `check_repos_config.sh:108`). This looks deliberate, and pushes still follow the git rules.

## Summary
FAIL: remove the `Bash(at pr ready:*)` seed allow rule. The other findings do not block.
