## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
All 12 findings closed. The fix drops one rule detail, which breaks the phase 2 criterion "No rule is lost". `run-guard-remind.sh` is still fixed text only, so the security auditor is not needed.
## Findings: 5 (C:0 I:1 M:4)
1. [I] (diff) plugins/agents-core/skills/execute-plan/references/start-steps.md:80 — the closeout line format `Push: no stamp: <gate, reason>`, "for the owner's push", is gone from every file searched (run records excluded). A delegated run at a spent cap has no defined line to record for the owner.
2. [M] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:88 — the delegated-review stop rule lost "At the cap". "Only a `[C]` inside an acceptance criterion stops the run" now reads as covering the whole run, including a release or credentials item.
3. [M] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:75 — "a push the git rules allow is never a question or a stop" became "Never a stop" only. At L2 this file no longer forbids asking (line 195 covers L3; `agents-core:unattended-run` and the seed still forbid it).
4. [M] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:108 — "A change of scope or a product decision needs the user's approval" lost its condition (normalizing missing phases, criteria or checks). A product choice that keeps scope may now be asked instead of decided.
5. [M] (diff) plugins/agents-core/hooks/run-guard-remind.sh:19 — "start-steps.md while the step 4 review is not done" has no large-mode condition. A `normal` run compacted in phase 2 never has that review, so it can be sent to `start-steps.md` instead of `phase-loop.md`.
Report: docs/_plans/_runs/context-growth/phase-2/re-review-1.md

## Evidence
Below, `SKILL` is `plugins/agents-core/skills/execute-plan/SKILL.md` and `refs/` is `references/` beside it, in the phase 2 worktree.
- 1 closed: SKILL:161-165 (cap only, data or evidence loss, required failure, structural block). 2 closed: SKILL:75-89, 93-95.
- 3 closed: SKILL:67-68. 4 closed: SKILL:115-116. 5 closed: SKILL:197-207. 6 closed: SKILL:154-155. 7 closed: SKILL:186-188. 8 closed: SKILL:101-102.
- 9 closed: `run-guard-remind.sh`:18-19 names a reference per row state. "State file is missing" gets none, but that output carries its own action. See finding 5.
- 10 closed: `test-hooks.sh`:2659-2667. The base hook line holds "Load agents-core:execute-plan" and lacks the new wanted strings. I did not run the tests.
- 11 closed: the four reference headers lost the re-read sentence. 12 closed: refs/final-steps.md:5, SKILL:177.
- Q1 kept: old 59, 72, 76-77 (merge), 79, 80, 82, 87 (both), 108, 149, 166, 255, 260, 262 (both), 349. The `Merge pending:` and "Default decisions" clauses survive (refs/final-steps.md:83, refs/run-to-end.md:15-16).
- Q1 kept: old 263-264. "Park the item" is now carried by the `blocked` row (SKILL:164, refs/phase-loop.md:80-82). Old 251's "never a `Ruling:`" is at SKILL:162-164. Old 298 is a matching artifact (refs/final-steps.md:5).
- Q1 changed: old 77 "never a question" (finding 3), 132 (finding 4), 173 (findings 1-2). Old 208, 214, 227, 243, 266, 276, 285 only lost headings or lead words.
- Q2: not complete. SKILL:88-89 holds the stop rule and the push stamp; refs/start-steps.md:78-81 holds the `Ruling:` and "At the cap that ruling stands". Missing: findings 1 and 2.
- (a) Added by the fix: final repair trigger (SKILL:186-187, refs/final-steps.md:54); unavailable reviewer or peer (SKILL:187-188, refs/review-gates.md:122).
- (a) Added by the fix: tier mapping and "never waives" (SKILL:101-102, refs/rungs.md:26); other CLI only on the owner's ask (SKILL:124, refs/start-steps.md:66-68; SKILL omits "in their words").
- (a) Also in both: merge, release and deploy limit (SKILL:115-116, refs/repo-scope.md:28-30); Small mode skips step 4 (SKILL:130, refs/start-steps.md:91).
- (a) Step 5 list against refs/phase-loop.md: peer and one message (154-156 / 31-33); fix rounds (159-160 / 61-64); run the failing case first (166-167 / 86).
- (a) Same pair: no commit over a failure (169 / 104-105); re-validate triggers and drop rule (172-173 / 109-111).
- (b) Yes, fixed text only: the diff changes two `echo` strings with no `$` or backtick. No new data source, command or file read.
- Fix for finding 1: restore the format and "for the owner's push" in refs/start-steps.md:80, or in SKILL:89 (report gives 16466 of 16,500 characters).