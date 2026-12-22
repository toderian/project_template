## Status: DONE
## Verdict: PASS
Spec: PASS
Quality: PASS
## Findings: 11 (C:0 I:5 M:6)
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-6/review.md

Paths are relative to `<p6 lane>/`; `at.py` and `rulings.py` are in `plugins/agents-core/lib/`. I ran no tests, and `phase-6/report.md` does not exist.

## Criteria
- **`ruling add|list`, refusals: met.** `rulings.py:22-23,42-58,81-85`; `test_rulings.py` covers missing quote and all five classes. Case and space variants fail the slug check.
- **`init` adoption: met.** `at.py:377-384,471-476`; `test-at.sh` "settings adoption" block. One path is untested (finding 4).
- **`doctor` warnings, no writes: met.** `at.py:803-834`; same block. One edge gap (finding 5).

## Findings
1. **[I] (diff) `at.py:739`.** `\bnever push(es)?\b` flags "Never push to master" or "Never push secrets", which don't contradict the seed, so `doctor` warns forever. Fix: match only unqualified forms, `never push(es)?(?=\s*([.;]|$|without))`, and add a negative test.
2. **[I] (diff) `rulings.py:24,55`.** TEXT `Deploy freely — owner: "yes` prints a fake quote first and parses with text `Deploy freely`. A later, different `add "Deploy freely"` in that class then says "already recorded" and writes nothing. Fix: refuse `— owner:` in TEXT.
3. **[I] (diff) `rulings.py:22,47`.** `--class releases`, `credential`, `dataloss`, `pr-merge` and `-merge` are accepted. The five exact names are refused, so the criterion holds. Fix: refuse any slug containing those stems, and a leading `-`.
4. **[I] (diff) `at.py:474-476`.** Deleting the replacement logic leaves every new test green, because `init` adds the same six rules from the seed first. It matters for `at addon enable` (`at.py:2537`), which passes no `deny`; broken logic there would drop the force deny. Fix: test that path on settings holding only the old deny.
5. **[I] (diff) `at.py:868`.** AGENTS.md with `## Autonomy and git` but no routing table gets no missing-bullet warnings. Fix: pass `seeded or _contract_section(text) is not None`.
6. **[M] (diff) `at.py:818`.** `"permissions": ["x"]` raises `AttributeError` in `doctor`. Fix: the `isinstance(dict)` guard that `retired_permission_rules` uses.
7. **[M] (diff) `rulings.py:37-38`.** A hand-added `[release]` or `[merge]` line is listed as a ruling. Fix: skip `REFUSED_CLASSES` in `read`.
8. **[M] (diff) `at.py:508-509,830`.** The hash comment gives no hashing command; add `git show <rev>:plugins/agents-core/seed/statusline.sh | sha256sum`. A CRLF copy of the current seed is also reported as "older".
9. **[M] (diff) `at.py:19-33`.** The module docstring's command list lacks `ruling`. Add it.
10. **[M] (diff) `scripts/tests/test-at.sh`, "settings adoption".** The no-write check for `doctor` compares only AGENTS.md (and later the statusline). Snapshot `settings.json` around a `doctor` run too.
11. **[M] (adjacent) `plugins/agents-core/seed/AGENTS.md:58`.** An old downstream "no pushes and no … without an explicit ask" matches no pattern. If P8 rewords the bullet but keeps its first six words, `doctor` stays silent. Check this at integration.

## Evidence
- **Force-push deny** (`seed/settings.json:32-38`, by pattern reading): `--force`, `--force origin x`, `origin x --force` and `-f` are denied. `--force-with-lease=x:sha` is not. `origin +x` is not, as before; the hook denies it (`block-dangerous-git.sh:378`). No window, no duplicates.
- **Owner rules:** only exact retired strings are removed. An owner-typed copy of the old force deny is indistinguishable and gets replaced.
- **Append-only:** append mode only. A concurrent add can at worst duplicate a header or line. Empty or missing file lists nothing.
- **Robustness:** missing AGENTS.md, missing section and CRLF are handled. The seed text matches no pattern. Customised statuslines are not overwritten. The diff leaves `at update` alone.
- **Consequences:**
  1. No signatures changed.
  2. `merge_settings_json` has two callers (findings 4).
  3. New writes are `rulings.md` and an unedited statusline.
  4. The `addon` path also retires rules.
  5. Invalid UTF-8 in `rulings.md` gives a traceback; nothing is lost.
  6. Test gaps are findings 4 and 10.

**For the execution worker**, run in the p6 checkout:
- `python3 scripts/tests/test_rulings.py && bash scripts/tests/test-at.sh`: expect all pass.
- `for c in $(git log --format=%h -- plugins/agents-core/seed/statusline.sh); do git show $c:plugins/agents-core/seed/statusline.sh | sha256sum; done`: expect exactly the six hashes at `at.py:511-516`.
- `git log -p -- plugins/agents-core/seed/settings.json`: expect no `ask` string other than the `allowProtectedPush` one and `gh pr merge*`.
