## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:1 M:3)

Paths are under `<p8 lane>/plugins/`; `S` = `agents-core/skills`.

1. [I] (adjacent) `S/execute-plan/references/review-gates.md:112-113`
   - Claim: a new reproduced `[C]` gets "one more wave where it is authorized, else a follow-up".
   - Contradicts rule (a): a data-losing `[C]` is the owner's.
   - Fix: append "; one whose acceptance loses data or evidence is the owner's".
2. [M] (diff) `S/unattended-run/SKILL.md:82`
   - Claim: `at sup ready --pack` "warns when one of 4-7 has none".
   - Contradicts the renumbered list, which ends at 6 (`sup.py:699-704` warning classes).
   - Fix: "3-6".
3. [M] (diff) `agents-tasks/skills/complete-task/SKILL.md:132`
   - Claim: "Never report a PR as ready for review before it passes."
   - Contradicts the new manual route, where `at pr ready` never passes.
   - Fix: "before the ship checklist passes".
4. [M] (adjacent) `S/execute-plan/references/run-state.md:103-104`
   - Claim: a capped phase that is not `decide` is `owner-only`.
   - Contradicts rule (a). An agent could leave non-owner findings parked and ask the owner.
   - Fix, add: "This class is the driver's label, not a verdict on the findings: when none is owner-only, record a `Ruling:`, file follow-ups and continue."

## Evidence
**Task 1: all 18 fixed**

| # | Location |
|---|---|
| 1 | `S/execute-plan/SKILL.md:359-362` |
| 2 | `agents-core/seed/AGENTS.md:61-62`, `S/git-discipline/SKILL.md:114-116` |
| 3 | `complete-task/SKILL.md:128-132` |
| 4 | `execute-plan/SKILL.md:252-253` |
| 5 | `unattended-run/SKILL.md:61-67,122,135-136` |
| 6 | `unattended-run:175` |
| 7 | `git-discipline/references/autonomy-levels.md:114-116` |
| 8 | `agents-tasks/skills/task-ledger/references/repos-and-autonomy.md:75` |
| 9 | `S/subagent-protocol/references/agent-loop-recipes.md:34` |
| 10 | `review-gates.md:72`, `subagent-protocol/references/peer-check.md:94-96` |
| 11 | `unattended-run:172`, `peer-check.md:123-126`, `subagent-protocol/SKILL.md:183` |
| 12 | `execute-plan:255-256` |
| 13 | `unattended-run:174` |
| 14 | `execute-plan:364-366` |
| 15 | `seed/AGENTS.md:72` |
| 16 | `S/setup-project/references/adopting-updates.md:80-81` |
| 17 | `complete-task:172-174` |
| 18 | `subagent-protocol:268` |

**Task 2**
- (a) Same in `execute-plan:254`, `unattended-run:172,175` and `subagent-protocol:182-183`. Differs at findings 1 and 4.
- (b) Consistent. The max caps the level everywhere it is stated.
- (c) Word for word in the seed, `execute-plan:143`, `repo-scope.md:22`, `git-discipline:190` and `repos-and-autonomy:75`. `autonomy-levels.md:26-28` words it as a list ("merge, except the two rules in [Merges]"). Same meaning, not counted.

**Task 3**
- No new rule lets an agent do an owner-only action, and I found no P8 box unmet. `test_skill_commands.py` still fails per the implementer's report (P4/P6 commands); I ran no tests.
- `run-state.md` and rule (a) do not read together safely without finding 4's sentence.
