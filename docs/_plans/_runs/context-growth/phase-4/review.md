## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 4 (C:2 I:0 M:2)
1. [C] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:2516 — "without the coordinator line autoCompactWindow still turns the budget off" should fail: `WORKDIR` is not a git repo, so the setting is never read, 180010 exceeds 150000 and the strict hook returns rc=2, not rc=0.
2. [C] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:2519 — "an armed Codex coordinator keeps the pre-P4 rule (window set: no budget)" should fail for the same reason: Codex falls to the 150000 default and returns rc=2, not rc=0.
3. [M] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:2503 — shrink: "under 170k starts the phase" (context 1010) is subsumed by the new 169,999 case at line 2505.
4. [M] (pre-existing) README.md:218 — says a positive `autoCompactWindow` disables the budget for both clients, but an armed Claude coordinator still has one.
## Evidence
- Findings 1-2, by reading, not run: `WORKDIR="$(mktemp -d)"` (test-hooks.sh:30) is never `git init`ed; only directories under it are. `_guard_windows` (plugins/agents-core/lib/at.py:2023-2029) yields nothing when `git rev-parse --show-toplevel` fails, so `guard_budget` returns 150000. `AT_CONTEXT_GUARD=strict` is still exported (line 2364, unset at 2526). The old 120010 fixture passed both cases without ever reading `.claude/settings.json`.
- Fix for 1-2: run `git -C "${WORKDIR}" init -q` next to line 2492 and remove `${WORKDIR}/.git` next to line 2524, or give the P4 section its own repo as `cwd`. Keep the fixture at 180000; lowering it would make both cases vacuous again.
- Checklist: constant and comment met (context_doctor.py:10); 170k texts met (SKILL.md:142, context-budget.md:3 and :6, build.py:89, test comment and labels); boundary cases written but not run; raised fixture breaks two cases (findings 1-2).
- Item 2: only `guard_budget(..., coordinator=True)` from at.py:2057 yields the coordinator value. `git config agents.contextBudget` is checked first (context_doctor.py:19-22). `AGENTS_CODEX` turns the coordinator flag off. No hook or settings file holds another figure.
- Item 3: no old figure remains outside CHANGELOG history, and I found no "about N phases" sentence. The skill texts' 70k to 88k (compaction) and 55k (fresh session) are the measured figures. The comment's 65k to 90k is the plan's rounded compaction range: it contains 70k to 88k, not the 55k fresh start.
- Item 3, arithmetic: from 88k, two phases of about 46k end near 180k. The second still starts (about 134k), so "plus two phases" holds as an approximate reason, not as a ceiling.
- Item 4, fixtures and state: 169999 gives rc=0 and clears `.ctx`; 170001 is refused and writes `.ctx`, removed at 2508. Phase start and implementer dispatch at 180010 are refused. The reviewer and fixing-row cases return before measuring. `.ctx` is cleared before each case that reads it. `ctx-110` no longer appears in the P4 block.
- Items 5-6: `CONTEXT_BUDGET`, `sup_watch.py` and `sup_state.py` keep 150000; the phase diff touches only the five fenced files.
- Size: nothing flagged; test net +5 is the two boundary cases the checklist asks for.
- Not verified: whether a coordinator model with a 200k window would auto-compact before reaching 170k. The figure is the plan's decision.
- Execution worker must see these pass, all labelled `p4 context:`: "a coordinator over 170k is refused at phase start…", "that refusal needed no commit and left .ctx", "a coordinator under 170k starts the phase" (if kept), "a coordinator at 169,999 starts the phase", "a coordinator at 170,001 is refused", "an implementer dispatch that opens a phase is refused", "a reviewer dispatch is never refused", "an implementer dispatch inside a phase (row fixing) is not refused", "without the coordinator line…", "an armed Codex coordinator keeps the pre-P4 rule…", "hooks.json wires the PreToolUse Agent matcher…".
- Command: `bash plugins/agents-core/hooks/tests/test-hooks.sh` in the phase worktree. Expected on the current diff: FAIL on the two cases in findings 1-2; after the fix, no FAIL.
- Consequences 1: no signature changed; `guard_budget` callers are at.py:2057 and context_doctor.py:129, the latter without the coordinator flag.
- Consequences 2: `_guard_windows` yields nothing outside a git repo and falls through to the default, which causes findings 1-2.
- Consequences 3: contexts from 110001 to 170000 no longer write `.ctx` or add a note; this is intended.
- Consequences 4: the commit, phase-start, brief and dispatch paths all use the same `at run-guard context`.
- Consequences 5: n/a: no failure path or logging changed.
- Consequences 6: the 169,999 case fails if the budget is below 169999; the 170,001 case fails if it is above 170000 or the hook fails open.

Report: docs/_plans/_runs/context-growth/phase-4/review.md