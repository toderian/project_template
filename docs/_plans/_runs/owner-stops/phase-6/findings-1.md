# P6 fix round 1: merged findings

Sources: `review.md` (reviewer, PASS), `../phase-4/review-security.md` (security auditor, PASS for P6),
`../architecture-review-peer-2.md` (peer). Merged by site. Paths are under `plugins/agents-core/lib/` unless a
directory is given. Fix every item in one round; run only the scoped tests.

## Important

1. `at.py:739` — `\bnever push(es)?\b` flags "Never push to master" and "Never push secrets", which do not
   contradict the seed. Match only the unqualified forms, `never push(es)?(?=\s*([.;]|$|without))`; add a
   negative test.
2. `rulings.py:24, 55` — TEXT `Deploy freely — owner: "yes` prints a fake quote and parses as text
   `Deploy freely`. Refuse `— owner:` in TEXT.
3. `rulings.py:22, 46-47` — `--class releases`, `deployment`, `credential`, `dataloss`, `pr-merge`, `merge-` and
   `-merge` are accepted. Refuse a class that contains one of the stems `release`, `deploy`, `data-loss`,
   `dataloss`, `credential`, `merge`, and a leading or trailing `-`. `read` skips a hand-written line of a
   refused class (`rulings.py:37-38`). `list` ends with one line: rulings never cover release, deploy, data loss,
   credentials or merge, and no tool reads a ruling as permission.
4. `at.py:474-476` — deleting the replacement logic leaves every new test green, because `init` adds the same
   rules from the seed first. Test the `at addon enable` path (`at.py:2537`) on settings that hold only the old
   force-push deny: the new deny forms must be present afterwards.
5. `at.py:868` — an AGENTS.md with `## Autonomy and git` but no routing table gets no missing-bullet warning.
   Pass `seeded or _contract_section(text) is not None`.
6. Peer: when `at init` replaces the old force-push deny it prints one line naming the rule it removed and the
   rules it wrote, so an owner who typed that rule can put it back. Test the line.

## Minor

7. `at.py:818` — `"permissions": ["x"]` raises `AttributeError` in `doctor`; add the `isinstance(dict)` guard.
8. `at.py:508-509, 830` — say in the comment how a hash is made
   (`git show <rev>:plugins/agents-core/seed/statusline.sh | sha256sum`); compare with CRLF normalised.
9. `at.py:19-33` — add `ruling` to the module docstring's command list.
10. `scripts/tests/test-at.sh`, "settings adoption" — snapshot `settings.json` around a `doctor` run too.
11. `rulings.py:61` — a committed symlink at `.agents/rulings.md` makes `add` append outside the repository.
    Require the resolved path to stay under the root.
12. `at.py:538` — skip a symlinked `statusline.sh` in the refresh.

## Not in this round

- `at.py:492` (pre-existing): a symlinked `.claude/settings.json` is followed. Filed as a follow-up.
- `seed/AGENTS.md:58` wording against the bullet matcher is checked at integration with P8's text.
