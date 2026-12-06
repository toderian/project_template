## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Report: docs/_plans/_runs/push-policy/phase-3/review.md

I read the diff, the tree files and the logs. I ran nothing; `checks.log` shows 1101 hook tests and 13 `test_git_rules` tests passing.

## Findings: 9 (C:0 I:5 M:4)
1. [I] (diff) block-dangerous-git.sh:244-263, 430-433. A remote edit earlier in the same command is not an `ENV_SHAPE`. Take `git remote set-url origin <code-repo-url> && git push origin main` while `origin` is the hub. `push_verdict` resolves `origin` before the `set-url` runs, reads hub `allow`, and the push reaches the code repo with no question. Fix: set `ENV_SHAPE=1` when the push command also holds `remote (add|set-url|rename)`, `config .*remote\.`, or `insteadOf`. Add one test.
2. [I] (diff) pr_merge.py:345-361. Spike change 1 (a subagent never uses or writes the parent's yes) is not met on the merge path. `session()` reads env only, so a subagent running `at pr merge` can `park` under the parent's session id and later `take` the parent's yes. implementer.md lists this as a residual and the plan's Security note accepts it, but the spike calls it required. Fix: have the hook deny `at pr merge` when `AGENT_ID` is set and the verdict is ask. Otherwise the owner must record the residual as accepted.
3. [I] (diff) test-hooks.sh:289-345. The plan's "one test per destination gap" is only partly covered. Missing tests:
   - a `pushurl` or `insteadOf` rewrite that changes the identity
   - several `pushurl`s, where the strictest must win
   - a push with no remote named, resolved by `@{push}`
   - a URL given as the argument
   - `--repo`
   - a remote name after an unknown `cd`
   - a hub combined with a shape
   Only the origin-to-acme case, the path case and the `cd` case run. Fix: add one case each; they are cheap with `git config remote.origin.pushurl`.
4. [I] (diff) merge path tests. Nothing exercises `merge_gated` for the new rule:
   - `allow` merges with no grant
   - `deny` beats a grant
   - `ask` is satisfied by a grant, by a yes, or neither (`Merge pending:`)
   - a yes is consumed once
   The only new test is `merge_rule` in `test_git_rules.py:159-171`. Fix: add three or four `test-at.sh` cases next to `:2602-2622`.
5. [I] (diff) live-check.md. The P3 live check is incomplete. The allow, deny, hub, Codex `BLOCKED:` and merge allow/deny rows are NOT RUN because the fence blocked writing rules. The owner must run them, or the fence needs an exemption, before the CHANGELOG entry can claim a live check.
6. [M] (diff) block-dangerous-git.sh:274-280. The delete rule is narrower than the plan. A branch named exactly in the `"*"` entry is not refused when the repo's own glob `*` decides, and the same holds for a hub. Deviation 6 declares this. It is acceptable as a rare gap; record it in the CHANGELOG.
7. [M] (diff) block-dangerous-git.sh:152. The `codex resume` deny anchors at segment start, so `timeout 5 codex exec resume` passes. live-check row 4d confirms it. This is partial for spike change 4; Codex resume was never verified. Acceptable only if it is documented.
8. [M] (diff) owner-grant.sh:170 and grants.py:439. A recorded yes also reaches the `at notify "Run GRANT: Recorded: one-use yes…"` path, so the owner gets a grant notification for every yes. The `PENDING` path in `owner-grant.sh` repeats `store_root()`. Missing tests: yes expiry after 10 minutes, and a Write or Edit to `git-rules/pending/`.
9. [M] (diff) size. `grants.py` is +92 against the +70 ceiling, and `pr_merge.py` is +25/-1 against +20/-4. Neither overshoot is justified in the run files. Most of `grants.py` is needed (`harness_pid`, `park`, `yes`, `answer`, the CLI). About 8 lines can go: the banner comment `:363-365`, the `no_owner` docstring, and the `re.sub` in `_slot` (the hook already strips the session id). `pr_merge.py` can drop the `merge_rule` try/except (`:304-310`, about 6 lines), because `git_rules.check` already returns deny for an unreadable file, and call it directly. `release.sh` at -29 against -30 is not worth a finding.

## Evidence
- **Spike changes:**
  - Subagent `agent_id`: the hook is done (`:9`, `:284`, `:290`); the merge path is not (finding 2).
  - `<task-notification>` is skipped at `grants.py:431`.
  - The hook never emits `ask`; the live check shows empty stdout under Codex.
  - Resume deny is partial (finding 7).
  - Ancestor by comm skips `sh` (`grants.py:371-386`).
  - The hook reads `session_id` from the payload, and `pr_merge.session()` prefers `CODEX_SESSION_ID`.
  - The no-owner helper adds `AT_PEER_DEPTH`.
- **Decision correctness:**
  - `git_rules.check` precedence is unchanged. A `+` target reads deny. `plain_branch` is now applied to every target.
  - Force push is denied at `:346` and `:355`, before any rule, so it also holds on a hub.
  - Shapes read `"*"` only: the words before `git`, `-c`, `--config-env`, `--git-dir`, `--work-tree` (and their `=` forms), and `GIT_*=`, `export`, `declare -x`. `push_verdict` also reads `"*"` only for a path and an unknown remote.
  - The one-use yes is bound to session and harness PID, 10 minutes, and consumed by `take` after the review gates pass. The tests discriminate: s8 fails if the ancestor check is removed, and s3 proves the task-notification case.
  - `merge_gated`: allow needs no grant, deny beats a grant, ask passes on a grant or a yes, else the gate and `park`. The logic reads correctly but is untested (finding 4).
  - `release.sh` prints the atomic line and has no push or phrase check. Nothing tests that the printed line passes the hook; a minor gap.
- **Tests:**
  - The push section of `test-hooks.sh` runs under a temporary `XDG_STATE_HOME`. `test_git_rules.py` `Base` sets a temporary one too. No test touches the real store.
  - The deleted release-phrase and `protectedBranches` push assertions test behaviour that no longer exists, so removing them is fine.
  - The `allowProtectedPush` tests at `:282-285` still pass, but only because `-c` now reads the `"*"` entry, which parks.
- **Deviations:**
  - Deviations 1, 3, 4, 5, 7, 8, 9, 10 and 11 are acceptable.
  - Deviation 2 is partial (finding 7).
  - Deviation 6 is acceptable (finding 6).
  - Deviation 12 is finding 2.
- **Consequences:**
  1. Callers: `check` and `from_prompt` now go through `no_owner`, which keeps the `from_prompt` result.
  2. The `main` CLI of `grants.py` gained `park` and `yes`; both are fenced by the python-runs-`grants.py` regex.
  3. Newly reachable writes are `pending/<sid>.json` and `yes/<sid>.json` under the fenced store. A failed `park` still exits 2.
  4. Same-command `git checkout main && git push` is evaluated before the checkout. Pre-existing, and not changed by this diff.
  5. Failures read deny: the reader failing gives `deny`, and a missing `ps` or session gives park false and exit 2. No fail-open path was found other than finding 1.
  6. Failing inputs: finding 1's `set-url` form; a yes sent from a resumed child (s8); a yes sent after a non-yes prompt (s2).