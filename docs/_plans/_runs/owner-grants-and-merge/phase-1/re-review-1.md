1: open. The dash/underscore case is fixed, but path comparison brings a new defect (finding 1 below).
2: resolved. `_norm` now strips `*`, `_`, `` ` `` and `.` from the ends of each item, so `** merge` becomes `merge`. Covered by the test `owner-only: a bold label still matches its items` (test-at.sh:2140).
7: resolved. `_write_all` writes every temp file before any rename and removes the temps on any exception. Reads go through `sup_state.read_json`, which creates no directories. A failure part-way through the rename loop can still leave a partial write, but same-directory `os.replace` almost never fails and orphan `.tmp-*` files are never read as `*.json`.
8: resolved. owner-grant.sh passes `--event grant-<cksum> --session <id>` only when a session id is present. `run-guard.sh` is identical to HEAD (`git diff HEAD` is empty). The "notified once" test is at test-hooks.sh:1406.
9: resolved. The two new hook tests (`typed pack scope` and `typed autonomy on a profile`) are at test-hooks.sh:1408-1411.
10: resolved. at.py:1903 reads `add_parser("peer", help=`.
11: resolved. The two asserts are now one exact-output assert, `a profile merge grant is refused with exit 1` (test-at.sh:2106).

## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 1 (C:0 I:1 M:0)
1. [I] plugins/agents-core/lib/grants.py:308 — `_code_elsewhere` decides "elsewhere" by resolved path, not by repository, so a second checkout of the same repo counts as code elsewhere. Example: the run is in a worktree `/x/project_template-wt` and its `.local/repos.map` says `project-template: /x/project_template`. Then a mixed code+ledger repo passes as hub and a docs-only PR skips the merge grant. This is finding 1's bug class again. The fix is structural, not a new guard: compare `repo_key(target) != repo_key(repo)` (git common dir) in both the `code_repo:` branch (line 296) and the slug branch. It also covers a slug mapped to a pack worktree (sup_workers.py:1246 writes those).

## Evidence
- Item 1: grants.py:300-308 now settles slugs through `.local/repos.map` in the `slug: path` format that sup_workers.py:1246 writes. An unmapped or self-mapped slug counts as not elsewhere, and test-at.sh:2150-2158 covers both with the `grant_mixed` / `grant-mixed` names. Skipping `.config/repos.project.md` is defensible, because the map alone settles the question and fails closed.
- Item 2: the old regex already ate the label's `**`; the new strip removes the trailing `**` after the colon.
- Item 7: grants.py:157-174; `set_hub` reuses the same write path, so no write is duplicated.
- Item 8: at.py:1640-1652 needs both `--event` and `--session` and dedupes by exclusive create. If the run-guard directory is missing, it sends without dedupe, which the report states.
- Size: 620 to 707 lines, about +87. Of that, block-dangerous-git.sh +23 and the `hub.json` / `set_hub` work belong to items 3-6 (the auditor's scope). Within my items: grants.py +25 (`_write_all`, repos.map lookup) and tests about +34. The growth is justified, and none of it is a guard bolted on where a structural change was available. The `CLAUDE_CODE_ENTRYPOINT` check is item 5a, the auditor's.
- Consequences:
  1. Callers: `is_hub` and `record` keep their signatures. `_read` is removed and nothing still calls it.
  2. `read_json` returns the default on a missing file, a bad file or a wrong type, and has no side effects (sup_state.py:131).
  3. New reachable paths: `hub.json` writes and the `at notify` dedupe key in `$AGENTS_RUN_GUARD_DIR/<session>.sent/`.
  4. The `code_repo:` branch has the same path-versus-repo gap as finding 1 above.
  5. A write failure removes the temps, raises GrantError or OSError, and records nothing. The hook prints nothing.
  6. The repos.map tests would fail if the code still compared slugs with the directory name. No test covers a worktree-alias map entry (finding 1).

Report: docs/_plans/_runs/owner-grants-and-merge/phase-1/re-review-1.md