## Status: DONE
Report: docs/_plans/_runs/push-policy/phase-2/review.md
## Verdict: PASS
## Findings: 3 (C:0 I:1 M:2)

I did not run run-all.sh. checks.log shows only the new test file (9 tests, OK) and `build.py --check`. `test-at.sh` was not run, so its doctor and `at grant show` assertions are unverified against the new output lines.

**Important**
1. [I] (diff) `plugins/agents-core/lib/at.py:1999-2005`, `:2018-2021`, `:1111-1113`. Only `grants.set_rule` and `_rule_identity` are tested. These have no test:
   - the `at grant rule` argument parsing, including the `unset == bool(val)` toggle;
   - the `.` branch of `_rule_identity`;
   - the rule lines in `at grant show`;
   - the doctor lines and the ERROR classification.

   For example, `at grant rule unset . push master allow` and `at grant rule . push master` (no verdict) are never exercised. Smallest fix: add 4-5 `ga rule …` and `at doctor` assertions to `test-at.sh`, run under a temporary `XDG_STATE_HOME`. The set, unset, `show` and broken-file cases, plus a usage failure, would cover it.

**Minor**
2. [M] (diff) `plugins/agents-core/lib/at.py:1113`. `"BROKEN" in line` classifies the severity by sniffing text. The OK line embeds the store path, so a path containing "BROKEN" would print as ERROR. Smallest fix: use `git_rules.load()[0] is None`.
3. [M] (diff) `plugins/agents-core/lib/grants.py:209-212`. If `json.dump` raises, the `.tmp-` file is left in the store. Wrap it in try/except that unlinks the temp file.

**Spec**
- `check()`, schema, store location and precedence match the plan: exact key, then globs in file order, then the hub's push allow, then `"*"`, then DEFAULT.
- A file entry for the repo overrides the hub default, as the plan says.
- `force_push` is a fixed deny, and a broken file or unknown value denies everywhere.
- The writer is only in `grants.py` (`set_rule`), the reader has a CLI, and there is no hook edit.
- The size table is within every ceiling.
- Test coverage of the P2 list: defaults, exact over glob over `*`, hub default and override, broken file, no identity, `unset` and slug are all covered.

**Rulings**
- (a) Right fix. Add `"python3 scripts/tests/test_git_rules.py"` to STEPS before the commit, since otherwise the pre-commit gate never runs it. Also add it to the `can_share_batch` case list if it is parallel-safe; it uses a temporary store and only a `chdir` with a cleanup, so it looks safe.
- (b) Keep it conditional. Plan Risks line 273 says to "extend the `set_hub` warning (`grants.py:235-238`)", which is the conditional warning for repos that track code. A docs-only hub is not the mistaken-mark case. No unconditional change is needed, and the pinned `test-at.sh:2479` output stays valid. `grep` finds no test pinning the extended text.
- (c) ERROR is right. A broken file denies every push and merge, and `_print_doctor_findings` exits 1 on ERROR. That is the loud signal wanted.
- (d) Keep both. The plan itself asks for `at doctor` to print the effective rules (so `describe` is needed) and for `at grant show` to list the rules. Neither is an extra.