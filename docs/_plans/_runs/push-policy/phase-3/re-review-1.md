## Status: DONE
## Verdict: PASS
Report: docs/_plans/_runs/push-policy/phase-3/re-review-1.md

I ran nothing. `checks.log` `## fix round 1` shows build OK, `test_git_rules` 17 OK, `test-hooks.sh` 1175 passed, `test-at.sh` 855 passed and `test-release.sh` 17 passed, all with 0 failed.

## Findings: 3 (C:0 I:1 M:2)
1. [I] (diff) block-dangerous-git.sh:520. The subagent merge fence matches `at[[:space:]]+pr`, so `python3 plugins/agents-core/lib/at.py pr merge <url> --task T` in a subagent is not seen. `lib/at.py` exists, and the grant fence at :546 already uses `at(\.py)?`. A trailing `# --no-ask` comment also satisfies the `grep -qv -e '--no-ask'` test, while `pr_merge.main` still sees `ask=True`. This leaves the round-0 finding 2 path open only for a deliberately rerouted subagent, the same class as the accepted `import pr_merge` residual. It is not a normal-path hole, so it does not block. Smallest fix: `at(\.py)?[[:space:]]+pr` at :520, and add one test for the `at.py` form.
2. [M] (diff) block-dangerous-git.sh:505-512. Two everyday commands are now refused:
   - A read of the hook script by a command outside the allowlist at :506, such as `sed -n 1,40p …/owner-grant.sh`, is refused. `cat`, `head`, `grep`, `ls`, `git diff` and `git add` still pass.
   - `python3 -m py_compile lib/grants.py` is refused. The `grants\.py` alternative at :512 matches any python command that names the file.
   
   Both refusals are clear, and the Read tool still works. Smallest fix: add `sed|awk|nl|less` to the :506 allowlist, and anchor the :512 `grants\.py` alternative to a verb or `-m`.
3. [M] (diff) test-hooks.sh:440-441. `put_rules '{}'` appears twice in a row. Delete one.

## Evidence
- **Blocker 1 (remote edit before a push):** fixed at :454. A `git config` or `git remote add|set-url|rename|remove|rm` segment sets `ENV_SHAPE` before the push segment runs. `check_push_segment` copies it into `PUSH_SHAPE` (:311), and `push_verdict` then takes the `-` strict path (:253, git_rules.py:77-82). Tests at test-hooks.sh:382-383 (`set-url && push`, `config pushurl; push`) and :388 (the hub allow does not apply) cover it.
- **Blocker 2 (subagent on the merge path):** fixed for the `at pr merge` form. The hook at :520 denies a subagent's call without `--no-ask`. `--no-ask` skips both `park` and `yes peek` in pr_merge.py:762-765. `park` refuses over a live pending entry for another key (grants.py:629). Pending and yes are keyed by the PR url. Tests: test-hooks.sh:430-432, and test-at.sh:925-932 (a yes covers one PR once, `--no-ask` neither parks nor takes, a second PR cannot park). The `at.py` gap is finding 1.
- **Blocker 3 (destination tests):** fixed, test-hooks.sh:396-423. It covers a URL argument, scp form, `--repo=<url>`, `--repo <name>`, an unknown `cd`, `pushurl`, several push URLs (strictest wins), `insteadOf`, `@{push}`, the url followed through `@{push}`, and `mirror`. Hub plus shape is covered at :386-388.
- **Blocker 4 (`merge_gated` tests):** fixed, test-at.sh:903-932. It covers deny with no grant, deny beating a grant (rc=3), allow with no grant, ask satisfied by a grant, ask parking then a yes merging once, and a yes never covering another PR.
- **Coordinator decisions:** an unresolved destination takes the strictest rule of the whole file. `strict()` takes the max over `(None, *rules)`, and the test at :376-384 uses a repo deny that `"*"` and the default lack. The live-check finding is closed by ruling, and I did not reopen it.
- **Everyday commands:**
  - `git push origin feat/x`, `git push -u origin HEAD`, `git push origin v1.2.3` and `git push --tags` resolve through :375-414 and give allow under the default rules. A bare `git push` with no upstream goes to `-`, and the default feature branch is allow.
  - `… feat/x >/dev/null 2>&1` passes: the redirect tokens are skipped (:369) and the `&` splitting is harmless. Test at :395.
  - `git commit -m "… git push …"` is quote-stripped before the push check, and the text-only cases at :437-439 pass.
  - Reading the hook script with `cat`, `grep` or `git diff` passes. `python3 scripts/build.py` and `python3 scripts/tests/test_git_rules.py` match none of the :510-512 alternatives. Running the test suites does not name the fenced files.
  - A push with an inline `# comment` now reads `#` as a refspec and gets deny_literal. This is a rare form and I did not count it.
- **Size:** growth is justified. Every added block answers a named finding.
  - block-dangerous-git.sh: `push_verdict` (:246-270), the shape loop (:331-340), the fence regexes (:504-527, security C3), and the quoted-git and `bash -c` handling (:129-131, :515-518, security C4).
  - grants.py: `harness_pid`, `park`, `yes`, `answer`, `no_owner` and the CLI are all called by the hook or `pr_merge`.
  - I found no dead or duplicated line in the .sh, `grants.py` or `git_rules.py`. The only removable line is finding 3, which sits in a test file. The :129-131 and :515-518 pair is the one block that answers a pre-existing finding, security C4, rather than a P3 criterion. Dropping it would lose that fix, so I do not recommend it.
- **Consequences:**
  1. Callers: `no_owner` is used by `from_prompt`, `park` and `answer`. `cmd_merge` gained a defaulted argument, so its other callers are unaffected.
  2. Helpers: `grants.yes` and `park` fail closed when there is no session, no ancestor or a stale record.
  3. New paths: they write `git-rules/pending|yes/<sid>.json`, which the store fence covers (the Write test at test-hooks.sh:502-503).
  4. The same-command `git checkout main && git push` is evaluated before the checkout (pre-existing, unchanged).
  5. Failures: an unreadable rules file gives deny, and a failed reader gives deny.
  6. Failing inputs: finding 1's `at.py pr merge` form and `# --no-ask` comment, and the `set-url && push` form (now tested).