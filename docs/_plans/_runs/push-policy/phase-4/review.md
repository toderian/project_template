## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Report: docs/_plans/_runs/push-policy/phase-4/review.md

## Findings: 4 (C:0 I:2 M:2)
1. [I] (diff) CHANGELOG.md:20 (Migration line) — "No action needed" is false for a repo with `git config agents.protectedBranches "main release/*"`.
   - `push_verdict` (hook `:247`) reads only `git_rules.py`, so that config no longer gates pushes. `agents.protectedBranches` now feeds only the stack-lease, peer and `pr_merge` code (hook `:137`, `:320`, `:351`).
   - A push to `release/x` was refused before and is now allowed by default. The old docs told owners to use that setting. The removed git-discipline text was its only description, and nothing replaces it.
   - Fix: add "`agents.protectedBranches` no longer decides pushes; use `! at grant rule . push 'release/*' ask`." Drop "No action needed".
2. [I] (diff) CHANGELOG.md:5-22 — the P3 live-check results are missing. The plan (P3 section, "Record both results in the CHANGELOG entry") requires them. `phase-4/../phase-3/live-check.md` exists.
   - Fix: add one `Checks:` bullet: one `PARKED:` push, a yes, the retry passes; a `BLOCKED:` push. Add the codex-live result, and say the custom allow, deny and hub rows were not run live (state.md decision).
3. [M] (diff) git-discipline/SKILL.md:105, seed/AGENTS.md:65, CHANGELOG.md:16 — "A plain request from the owner to push is honoured with no typed phrase" and its copies mislead.
   - A request alone does not pass an `ask` rule. The hook parks the push, and only the owner's yes after `PARKED:` releases it.
   - Cut the sentence in all three places. This also trims the text net toward the -20 target.
4. [M] (diff) git-discipline/SKILL.md:112 and references/autonomy-levels.md:50 — "a code PR needs the owner's merge grant" is stale. `pr_merge.py:339-344` shows a merge `ask` rule is also released by the owner's plain yes. A git rule `deny` blocks the merge even under a grant (`:337`).
   - Also `unattended-run/SKILL.md:200` says "A `PARKED:` push or merge". Merge refuses with a gate and `Merge pending:`, never `PARKED:` (`pr_merge.py:343-344`). Say "push", or "a parked push, or a merge waiting on the owner".

## Evidence
- Criterion 1 (phrase removed): the grep for `release push|RELEASE_PHRASE|release_push|end_release` finds only CHANGELOG history and line 15, the negative tests (`test-hooks.sh:2171`, `test_sup_ask.py:421`) and `test-release.sh:122` (a negative assertion). `grants.py` has no "release" at all.
  - `allow merge` still works: `GRANT_PHRASE` and `PHRASE` keep it, and those tests are untouched (`test-hooks.sh` around `:2168`). `at grant merge`, level phrases and hub (`grants.py:258`) are kept. Only the release hook cases were removed.
- Criterion 2, true against the code:
  - Defaults match `git_rules.py:24`: main, master and develop ask, `*` allows, merge asks.
  - Hub allows a push (`git_rules.py:68`). The one imprecision is that an explicit repo rule beats hub.
  - Force push is always deny (`git_rules.py:57`).
  - The yes words match `grants.py:271`; the window is `YES_TTL`=600, which is 10 minutes.
  - Any other owner prompt drops the pending entry; a `<task-notification>` prompt keeps it (`grants.py:341-347`).
  - Alone in the message means at most 40 characters, trailing `.` or `!` stripped.
  - `at grant rule` syntax matches `at.py:2003-2009`; the slug form is also accepted, and the shipped text omits it.
  - `--no-ask` matches `pr_merge.py:526`. The PARKED and BLOCKED wording matches hook `:286-297`. `release.sh:9-12,159` prints the line and never pushes.
- Criterion 2, stale or false: findings 1, 3 and 4.
  - Remaining pre-existing stale comment: `test-hooks.sh:120` ("protected branches are the owner's: no marker").
  - README.md has no old-flow text.
  - The plan's P4 paths for `repo-scope.md:20-27`, `repos-and-autonomy.md` and `supervise/` do not exist or hold no push text. This is not a miss.
- Criterion 3: the rules are described in two places, git-discipline and seed/AGENTS.md:63-65. The seed repeats PARKED, BLOCKED, `Needs you:` and the plain yes.
  - Cut seed lines 64-65 to "`PARKED:` = ask the owner in chat and go on; `BLOCKED:` = do not retry. Rules: `agents-core:git-discipline`."
  - Other cuts: the plain-request sentence (finding 3), and the duplicate list of refused commands at git-discipline `:107-108` if it is already in the seed.
  - Skills are named by full id. No `description` field changed.
  - `execute-plan/SKILL.md:69` and `unattended-run/SKILL.md:181,200` appended sentences to existing long lines. Break them out or shorten them.
- Criterion 4: the heading `## 1.28.0 — 2026-12-06` matches the 1.27.1 format. Known limits match phase-3 followups, items 3, 11 and 12 (one limit is stated twice in the entry); apart from findings 1 and 2 it is honest and short.
- Criterion 5: git status shows no generated file modified.
- Consequences:
  - (1) callers: `release_push` and `end_release` have no callers left.
  - (2) the `git_rules` fallthrough is read: an explicit repo rule, then hub, then `*`, then default.
  - (3) new paths: `grants.py` `answer` and `park` write only the pending and yes slots.
  - (4) other paths: `agents.protectedBranches` is still read elsewhere (finding 1).
  - (5) failure paths: n/a, the diff changes no failure path.
  - (6) the new negative test fails if the phrase is re-added (`release-9.8.7.json` would be written).