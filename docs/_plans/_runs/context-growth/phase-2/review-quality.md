## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 9 (C:2 I:3 M:4)
1. [C] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:136 — 5.8 says "File follow-ups and write a `Ruling:` per open finding" with no exceptions. The data-loss, required-failure and structural-round limits are only in `references/phase-loop.md:69-84`. A coordinator compacted at the cap self-rules a data-loss finding, and 5.10 then lets it commit.
2. [C] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:59 — `run-to-end.md` is read "when step 3 arms the run guard". It is no step's reference, so neither the Process reread rule nor the reminder brings it back. After a compaction in step 5 the coordinator lacks "baseline acceptance, merges and evidence loss stay the owner's", and may write its own `Ruling:` and go on.
3. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:63 — how a turn may end is incomplete. "An out-of-turn `WAITING` requires ... a verified way to wake this coordinator" and "wait in the open turn" are only in `references/run-to-end.md:13-20`. A compacted coordinator with a live worker but no wake ends on `Run: WAITING`, and the run stalls.
4. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:92 — the gate "No level authorizes a merge outside `at pr merge`, a release or a deploy" is only in `references/start-steps.md:55`. A coordinator compacted at step 5 or 8 can dispatch a release or deploy worker at L3; the step 8 entry says nothing against it.
5. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:81 — `review-gates`, `run-state`, `rungs`, `repo-scope`, `scripted-driver`, `runtime-codex`, `inline-execution`, `watch-and-heartbeat` and `revalidate` are no longer linked from `SKILL.md`; they are now two levels deep. A Codex coordinator compacted at step 5 reads only `phase-loop.md`, which names neither `runtime-codex.md` nor `run-state.md` §"Resume".
6. [M] (diff) plugins/agents-core/hooks/run-guard-remind.sh:19 — rows are phases, not steps. Compaction during the step 4 critic shows "phase 1 (pending)", which points at step 5 and can skip the critic. With every phase committed there is no open row, so no step 6-8 reference is named.
7. [M] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:2659 — the "from state.md" case passes with the hook change reverted (old text: "resume from state.md"). No case rejects the old unconditional "Load agents-core:execute-plan", so re-adding that line passes all cases (A3).
8. [M] (diff) plugins/agents-core/skills/execute-plan/references/run-to-end.md:4 — the reread rule is restated in all four reference headers, against "says once". The copies already differ: "while the run is unfinished" here, "while in that step" in `SKILL.md`.
9. [M] (diff) plugins/agents-core/skills/execute-plan/references/final-steps.md:7 — "Run step 5.12 first" does not name `phase-loop.md`. A coordinator compacted in step 6 rereads only `final-steps.md`, and runs 5.12 from the summary without `revalidate.md` or the re-baseline procedure.

## Evidence
- Compaction walk, steps 0-4 and 6-8: the reread rule (`SKILL.md:75`) covers each step's own reference. Gaps are findings 4, 6 and 9.
- Compaction walk, 5.1-5.12: 5.1, 5.3 and 5.11 are complete in `SKILL.md`. 5.2, 5.4-5.6, 5.9, 5.10 and 5.12 recover on reread. 5.7 and 5.8 give finding 1.
- What the coordinator may run itself stays in `SKILL.md` §"Purpose"; step order stays.
- Duplicates: the shared step headings are harmless. The 5.x summaries repeat "default two rounds" and "one fix round" from `phase-loop.md`; the checklist requires command and done test, so no separate finding.
- Links resolve from each reference's own directory. Skill ids in the new text are full; no new harness-specific wording.
- Size: none flagged. The text grows 124 lines net, from entries and headers; code +1, tests +3.
- Not run: `test-hooks.sh` (quiet-machine fence), so the three new cases are unexecuted. The revert result in finding 7 comes from reading the strings.
- Consequences 1: n/a, no function signature changed.
- Consequences 2: `run_guard_open` in `hooks/lib/run-open.sh:69-105` also emits "not started" and "every phase is committed" lines, which have no open row (finding 6).
- Consequences 3: the reminder writes only stdout into model context; nothing new is persisted.
- Consequences 4: `hooks/run-guard.sh:727` (unchanged) still says to load the skill only if its text is gone, with no truncation-marker case. This does no harm while the skill is under the limit.
- Consequences 5: hook failure paths are unchanged (silent, exit 0).
- Consequences 6: the two other new cases fail on the old output; see finding 7 for the third.

Report: docs/_plans/_runs/context-growth/phase-2/review-quality.md