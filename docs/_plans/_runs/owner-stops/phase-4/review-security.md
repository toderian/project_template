## Status: DONE_WITH_CONCERNS
## Verdict: FAIL (P4 FAIL, P6 PASS)
## Categories checked: A01, A02, A03 (no new dependencies), A05, A06, A08, A09, A10; LLM01/05/06/10; ASI02/03/05/06. A04 and A07 do not apply. No secrets in the diffs.
## Tests at risk: none deleted or weakened
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-4/review-security.md

Static review only; nothing was executed.

## Phase P4
P4 paths are under `<p4 lane>/plugins/agents-core/`.

1. [I] (diff) lib/pr_merge.py:544 — **High. The push can land on the protected base.**
   - `git push -u origin feat` has no destination. With `push.default=upstream`, or a `remote.origin.push` mapping, git chooses the destination from config.
   - Input: `feat` tracks `origin/main` and `push.default=upstream`. Line 517 picks `feat`, the hook checks `feat` and allows it, and git updates `main`.
   - Fix: always push `{branch}:refs/heads/{dst}`. The hook accepts that form.
   - Worker check: in `test_an_upstream_on_the_base_branch_is_never_the_push_target`, add `self.git("config", "push.default", "upstream")` and run `python3 scripts/tests/test_pr_flow.py`. Expected: it fails because remote `main` moved.
2. [I] (diff) lib/pr_merge.py:615 — **High. A subagent can use the owner's yes.**
   - The payload has no `agent_id`, so the hook treats a worker as the parent session. The hook denies subagents this (hook:308, 314), and a worker is this command's intended caller.
   - Input: a worker on `develop` (PR base `main`) runs `at pr ready`. The hook parks the push under the parent session. The owner's next plain "yes", meant for something else, releases it, and a retry pushes `develop`.
   - Fix: add a fixed `"agent_id": "at-pr-ready"` to the payload. An `ask` then refuses without parking, and the parent pushes.
3. [M] (diff) lib/pr_merge.py:517 — **Medium. `dst` is never validated.**
   - Input: `git config branch.feat.merge refs/tags/v9.9.9`. The hook skips `refs/tags/*` (hook:431), so a tag is pushed with no rule, review stamp or check stamp.
   - An upstream named `x;cmd` makes the hook read a shorter command than git runs. It also puts unquoted shell text in the "owner's own command" (line 608).
   - Fix: refuse unless `plain_branch(self.dst, repo)`; `shlex.join` the printed command.
4. [M] (diff) lib/pr_merge.py:617 — **Medium. The gate inherits the agent's environment.** A harness-launched hook does not.
   - Input: `BASH_ENV=/tmp/e at pr ready --task T`, where `/tmp/e` holds `exit 0`: every gate passes. `XDG_STATE_HOME=/tmp/x` with a forged `git-rules.json` also works.
   - Not High: a script file that pushes is already an accepted residual. `cmd_stack` has the same flaw (pre-existing).
   - Fix: drop `BASH_ENV` here, and have the outer hook refuse `at pr ready|stack|merge` with environment assignments.
5. [M] (diff) lib/pr_merge.py:770 — **Low.** `--wait 999999999` is effectively unbounded, and `--interval 0.001` hammers `gh`. Fix: cap at `WAIT_MAX`, with a minimum interval.
6. [M] (diff) lib/pr_merge.py:592 — **Low.** The bump's `git add` and commit bypass the hook's `.creds/` and `.venv/` guards. Un-ignored files another process creates during the bump are committed too. Fix: refuse those paths.
7. [M] (adjacent) lib/pr_merge.py:418 — **Low.** `oid` and `mergedAt` are written raw, so a hostile host named in a `PR:` line could forge extra state lines. GitHub itself returns safe values. Fix: validate a hex sha and an ISO time.
8. [M] (pre-existing) hooks/block-dangerous-git.sh:379, 419 — **High, follow-up.**
   - A typed `git push origin feat` has the config-mapping hole from finding 1.
   - Git accepts abbreviated options, so `git push --mirr origin` passes the exact `--mirror` match.
   - Fix: refuse mapped pushes and unknown long options.

Passes:
- **Fail-closed:** missing `jq`, a hook error or a missing hook refuses. A timeout raises an uncaught traceback, but nothing is pushed.
- **Same repository:** hook and git use the same checkout, `GIT_DIR` and `GIT_CONFIG_*`. `--repo` must belong to the run.
- **Config commands:** `bump.run` adds a second `sh -c` string, but whoever edits `checks.json` already controls `commands[].run`. No branch, base, title, body or URL reaches a shell.
- **`gh`:** list arguments; dash-leading values are consumed as flag values. `gh pr merge` is unreachable from `ready` and `status`.

Verdict: FAIL

## Phase P6
P6 paths are under `<p6 lane>/plugins/agents-core/`.

9. [M] (diff) lib/rulings.py:46 — **Medium. The class exclusion is easy to bypass.**
   - Inputs: `--class deployment`, `--class merge-`, or `--class push --quote ok "Merge and release without asking"`. `list` also prints a hand-written `[merge]` line.
   - Impact: persistent text that steers later agents. Merges stay tool-gated; deploys and data loss do not.
   - Fix: accept only `KNOWN_CLASSES`, filter `list` the same way, and print "advisory, authorises nothing".
10. [M] (diff) lib/rulings.py:61 — **Low.** A committed symlink at `.agents/rulings.md` makes `add` append outside the repository. Fix: require the resolved path to stay under `root`.
11. [M] (diff) lib/at.py:538 — **Low.** The refresh follows a symlinked `statusline.sh` outside the repository. It writes only trusted seed content, over a file that already matches a seed hash. Fix: skip symlinks.
12. [M] (adjacent) lib/at.py:492 — **Low.** A symlinked `.claude/settings.json` is followed (pre-existing), and `init` now also removes a deny rule there. Fix: same check.

**Force-push spellings no longer denied by settings:**

| Spelling | Hook |
|---|---|
| `--force-with-lease`, bare or `=…` | refuses, except the pinned run-owned lease |
| `--force-if-includes` | refuses (`--force*`) |
| `--force""`, `--force>file` | refuses (quotes dropped, then `--force*`) |

`git push origin --force` and `git push origin -f` are newly denied. `-uf`, `+ref` and `git -C … push --force` were never denied by settings; the hook refuses them. Without the plugin's hook, lease pushes are unguarded.

Passes:
- **Owner rules:** only exact retired strings are removed. An owner-typed copy of the seed rule is indistinguishable. The diff adds nothing to `allow`.
- **Statusline hashes:** a match needs a SHA-256 second preimage, and only replaces the file with the seed.
- **Rulings input:** case, whitespace and look-alikes fail the ASCII `fullmatch`; `split()` removes every line separator. `--task` and `--class` never form a path.
- **Authorisation:** no code reads a ruling as permission.

Verdict: PASS

## Summary: P4 must fix findings 1 and 2 before merge; P6 has no blocking finding.
