# Mechanical check of fix round 2, phase 2

`skill/` is `plugins/agents-core/skills/execute-plan/` in the phase 2 worktree. "Old" is `skill/SKILL.md` at 382ae54.
Method: old sentences searched in the 5 new files with whitespace and list markers normalised and the
`](references/` link prefix removed. No test ran.

## a. Blocking finding of re-review-1.md: holds

- Old line 173, "At the cap that ruling stands, and a push stamp still missing is a closeout line for the owner's push (`Push: no stamp: <gate, reason>`), never a mid-run question; only a `[C]` inside an acceptance criterion stops the run." Found word for word once: `skill/SKILL.md:89` (runs to line 91).

## b. The three other restorations: hold

- Decision classes: old line 80 ("Every run applies the decision classes ...") once at `skill/SKILL.md:77`; old line 82 ("An owner-started run reads level `decide` ... \"Default decisions\".") once at `skill/SKILL.md:79`.
- Guess, park the item: old line 263 ("If every path forward is a guess, ...") once at `skill/SKILL.md:167`; old line 264 ("Park the item and go on ...") once at `skill/SKILL.md:167-168`.
- "in their words": the old sentence (old line 159, "Only when the owner asked, in their words, ...") once at `skill/references/start-steps.md:65`. The restoration in step 3 is the phrase, not that sentence: `skill/SKILL.md:127`, "Another CLI implements only when the owner asked for it, in their words." The phrase therefore stands twice.

## c. The 4 Minor items of re-review-1.md

- 2, "At the cap" lost: `skill/SKILL.md:89` "When the owner delegated review decisions (step 3 logs their `Ruling:`): At the cap that ruling stands, ..."
- 3, "never a question" lost: `skill/SKILL.md:75` "A `PARKED:` push is a parked row; a push the git rules allow is never a question or a stop."
- 4, scope-change condition lost: `skill/SKILL.md:110` "If phases, acceptance criteria, or checks are missing, normalize the plan before implementation: a change of scope or a product decision needs the user's approval; ..." (old line 132, once). `skill/references/start-steps.md:40` now says "Missing phases, acceptance criteria or checks: normalize the plan as SKILL.md step 1 says."
- 5, large-mode condition: `plugins/agents-core/hooks/run-guard-remind.sh:19` "(references/start-steps.md while the step 4 review of a large-mode run is not done)".

## d. Nothing outside those sites: does not hold

Two hunks of `fix-2.patch` in `skill/SKILL.md` belong to no site of a to c. Both reword a lead-in line of an entry.

- `skill/SKILL.md:59`: "holds the detail of waiting, decisions and status answers." became "has the detail."
- `skill/SKILL.md:116` (step 2): "Fix each repo's work mode, branch and autonomy:" became "Record them per repo:".

Every other hunk is at a site above, or removes the second copy of a restored sentence (`references/phase-loop.md` §5.8,
`references/run-to-end.md`, `references/start-steps.md` steps 1 and 3).

## e. Old units still not found word for word, link prefix aside: 21

A condition word of the old unit is missing from the closest new unit in these 3 (listed, not judged):

- old 87 → `skill/SKILL.md:85`: "only" (the old unit's "self-rule (`Ruling:`) only ..." clause is a separate sentence after it).
- old 149 → `skill/references/start-steps.md:55`: named exception "inside files the phase must edit: stop and ask" (that wording is in the `skill/SKILL.md` step 3 entry).
- old 251 → `skill/references/phase-loop.md:69`: "never" ("never adjudicate it away with a `Ruling:`"; the `skill/SKILL.md` 5.8 entry says "never rule away").

## f. Size, links, hook: holds

- `wc -m` / `wc -l` of `skill/SKILL.md`: 16969 / 230 (limits 18,000 and 500).
- `references/*.md` links in `skill/SKILL.md`: 16 distinct targets, all files.
- `run-guard-remind.sh` changed in round 2, one line: the second `echo`, where "the step 4 review is not done" became "the step 4 review of a large-mode run is not done". Fixed text; this is item c.5.

Verdict: FAIL — check d (two lead-in rewordings at `skill/SKILL.md:59` and `:116`). Checks a, b and f hold.
