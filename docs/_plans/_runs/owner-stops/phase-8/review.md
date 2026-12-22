## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: FAIL (boxes 1 and 2: the push rule and the `at pr ready` instruction are wrong against the code)
Quality: PASS with concerns (no [C]; fix the [I]s)
## Findings: 18 (C:0 I:11 M:7)

Paths are under `<p8 lane>/plugins/`. `S` = `agents-core/skills`.

1. [I] (diff) `S/execute-plan/SKILL.md:357`: "a worker runs `at pr ready` in the code checkout". `pr_merge.py:119-126` looks for `state.md` under the current directory's git root, so a split ledger/code run exits 1. Fix: run it from the ledger checkout, with `--repo <code>`.
2. [I] (diff) `agents-core/seed/AGENTS.md:54`, `S/git-discipline/SKILL.md:112`: "default, protected and integration branches ask". `git_rules.py:24` asks only for `main`, `master` and `develop`; a `trunk` default or `staging` integration branch is allowed (`block-dangerous-git.sh:482-488`, p1). Fix: name the three and say others need `at grant rule`.
3. [I] (diff) `agents-tasks/skills/complete-task/SKILL.md:128`: `at pr ready` is the only route to push and PR. It exits 3 without a `ship` list (`pr_merge.py:528`) and 1 without `state.md` (`:126`). Fix: keep the manual checklist, push and PR fallback.
4. [I] (diff) `S/execute-plan/SKILL.md:252`: the structural round now runs by default and still ends "ask the user". This contradicts `unattended-run/SKILL.md:175` (park or follow-up). Fix: park, no question.
5. [I] (diff) `S/unattended-run/SKILL.md:62-65`: "Asked every time ... park or continue" at the ceiling contradicts `:170-175` ("none is a question"; record `Ruling:` and continue). Fix: drop question 1, or make it a `Defaults` override only.
6. [I] (diff) `S/unattended-run/SKILL.md:178`: "Options with a recommendation: take it; none is a question" has no owner-only exception. A recommended deploy or deletion reads as authorised. Fix: add "except owner-only items".
7. [I] (diff) `S/git-discipline/references/autonomy-levels.md:109-114`: an existing `Autonomy max: L1` no longer lowers anything, including PR creation, yet an explicit L2 task row is rejected. `repos-and-autonomy.md:77` says the level "cannot exceed" the max. The plan only removes the push veto. Fix: the max still caps the level; only the git rules decide pushes.
8. [I] (diff) `agents-tasks/skills/task-ledger/references/repos-and-autonomy.md:75`: "No level authorizes merge" became "a merge to a protected branch". This drops the ban on other code-PR merges. Fix: restore "a merge outside `at pr merge`".
9. [I] (diff) `S/subagent-protocol/references/agent-loop-recipes.md:34`: the row says "ready once `at pr ready` passes" and also excludes "ready-for-review". Fix: delete the exclusion.
10. [I] (diff) `S/execute-plan/references/review-gates.md:72`, `subagent-protocol/references/peer-check.md:91`: "credits/policy reported to the owner at once". In `warn` mode `peer.py:534-569` (p5) sends nothing; it notifies only for a required peer or a spent automatic gate. Fix: say so, and have the run report it.
11. [I] (diff) `S/unattended-run/SKILL.md:175`: only a `[C]` inside a criterion stops, so a data-losing `[C]` outside one is stamped and filed. `subagent-protocol/SKILL.md:~178` and `execute-plan/SKILL.md:258` require the owner's ruling. Fix: add that case to the row.
12. [M] (diff) `S/execute-plan/SKILL.md:253`: extra rounds lack "level `decide`/`full`" and "within the last two" (`task_objective.py:97-101,137`, p5).
13. [M] (diff) `S/unattended-run/SKILL.md:177`: `take --for` without `--ttl` fails for a resource with no `kind` (`lease.py:335-337`, p7).
14. [M] (diff) `S/execute-plan/SKILL.md:358`: `--serve` fails if the preview has no `serve` entry (`lease.py:329`), and the `preview:` command is then never run.
15. [M] (diff) `agents-core/seed/AGENTS.md:72`: "only owner-only or a verified wake" omits `Run: HANDOFF`.
16. [M] (diff) `S/setup-project/references/adopting-updates.md:80`: the L3 bullet is inserted unasked beside a stricter local line. Put that bullet into the same question.
17. [M] (diff) `agents-tasks/skills/complete-task/SKILL.md:171`: in a split run, rerunning `at pr ready` pushes only code, not the hub closeout commit.
18. [M] (adjacent) `S/subagent-protocol/SKILL.md:267`: "third fix round, where a review policy allows one" is the old rule.

## Recheck (lanes in fix rounds)
- `unattended-run:238-239` and `run-state.md`: "supervised `decide` has no default classes". p3 `run-guard.sh:393` feeds `sup_ask`'s default line, which includes the classes when the task names none.
- The `Awaiting merge:` finish rule and `Merge pending:` behaviour.
- The coordinator fence list (p2) and the lease push wording (p1).

## Evidence
- The ten owner classes equal `grants.py:518`. `pr status --wait` exits, ruling format, gate forgiveness and ceiling default match the code.
- Seed is 198 lines. The `SKILL.md` limits rest on the report's counts (largest 400). Every P8 box has a change. No tests were run.
- The free-form `Run: BLOCKED` text in `at.py` and `run_watch.py` is already fixed in p3.
- Consequences 1: the `task_run.py:1135` and `task_brief` defaults change only new run states.
- Consequences 2: the fallthroughs of `at pr ready` and `git_rules` give findings 1-3.
- Consequences 3: newly reachable push, PR and extra rounds give findings 4 and 7.
- Consequences 4: supervisor prompts that say "do not push" are intentional and unchanged.
- Consequences 5: finding 10.
- Consequences 6: the new `autonomy: L3` assert fails if the default reverts. `check_repos_config` has no test.
