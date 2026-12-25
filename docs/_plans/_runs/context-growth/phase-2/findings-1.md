# Open findings, phase 2 fix round 1

Merged by site from review-spec.md, review-quality.md and review-security.md. Line numbers are those of the
phase 2 worktree files (`pre-fix-1.patch` snapshot). `SKILL.md` below is
`plugins/agents-core/skills/execute-plan/SKILL.md`; `references/` is beside it. Where reviewers rate a site
differently, the higher severity is used.

1. [C] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:136 — the 5.8 entry says to write a `Ruling:` per open finding with no condition or exception. The old rule applies at the cap, gives a data- or evidence-loss finding to the owner, keeps a required failure blocking and forbids ruling away a structural-round block; those limits are only in `references/phase-loop.md:69-84`. Input: a coordinator compacted at the cap with an open data-loss finding self-rules it, and 5.10 lets it commit.
   Source: phase-2/review-quality.md (1), phase-2/review-spec.md (3, rated I)
2. [C] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:59 — `references/run-to-end.md` is read only "when step 3 arms the run guard". It is no step's reference, so neither the Process re-read rule (line 75) nor the reminder brings it back. Inputs: a compaction in step 5 loses the `AskUserQuestion` park and self-rule rule ("baseline acceptance, merges and evidence loss stay the owner's"), the decision classes, the merge and push "never a stop" rules and "honor an explicit run-wide stop"; a run whose guard cannot be armed never reaches the read trigger.
   Source: phase-2/review-quality.md (2), phase-2/review-spec.md (1, rated I)
3. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:63 — how a turn may end is incomplete: "an out-of-turn `WAITING` requires ... a verified way to wake this coordinator" and "wait in the open turn" are only in `references/run-to-end.md:13-20`. Input: a compacted coordinator with a live worker and no wake ends on `Run: WAITING`, and the run stalls.
   Source: phase-2/review-quality.md (3)
4. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:92 — "No level authorizes a merge outside `at pr merge`, a release or a deploy" is only in `references/start-steps.md:55`. Input: a coordinator compacted at step 5 or 8 dispatches a release or deploy worker at L3; the step 8 entry says nothing against it.
   Source: phase-2/review-quality.md (4)
5. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:81 — `review-gates`, `run-state`, `rungs`, `repo-scope`, `scripted-driver`, `runtime-codex`, `inline-execution`, `watch-and-heartbeat` and `revalidate` are no longer linked from `SKILL.md`, so they are two levels deep. Input: a Codex coordinator compacted at step 5 reads only `references/phase-loop.md`, which names neither `runtime-codex.md` nor `run-state.md` §"Resume".
   Source: phase-2/review-quality.md (5)
6. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:130 — "every required reviewer and the peer in one message" drops "where the policy requires it". Input: in small mode the peer joins only at the final review, so an agent following the entry runs a peer on every phase.
   Source: phase-2/review-spec.md (2)
7. [I] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:157 — "else the bounded final repair runs" covers every non-pass. The old rule starts repair only on a failed check, a `(diff)` critical finding or an unmet criterion. Input: an unavailable reviewer or peer, which consumes no repair.
   Source: phase-2/review-spec.md (4)
8. [M] (diff) plugins/agents-core/skills/execute-plan/SKILL.md:102 — "large mode" and "Small mode" are defined only in `references/start-steps.md` §0 and `rungs.md`. Input: after a compaction in step 4 nothing in context maps `mode: risky` or `mode: normal` to them.
   Source: phase-2/review-spec.md (6)
9. [M] (diff) plugins/agents-core/hooks/run-guard-remind.sh:19 — "the step the first open row is in" gives no reference for outputs with no row ("not started", "every phase is committed", "the state file is missing"), and rows are phases, not steps. Inputs: a compaction during the step 4 critic shows "phase 1 (pending)", which points at step 5 and can skip the critic; with every phase committed no step 6-8 reference is named.
   Source: phase-2/review-quality.md (6), phase-2/review-security.md (1)
10. [M] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:2659 — the "from state.md" case passes with the hook change reverted (old text: "resume from state.md"), and no case rejects the old unconditional "Load agents-core:execute-plan" line, so re-adding it passes every case (A3).
    Source: phase-2/review-spec.md (5), phase-2/review-quality.md (7)
11. [M] (diff) plugins/agents-core/skills/execute-plan/references/run-to-end.md:4 — the re-read rule is restated in all four reference headers although `SKILL.md` is to say it once, and the copies already differ ("while the run is unfinished" here, "while ... in that step" in `SKILL.md`).
    Source: phase-2/review-quality.md (8)
12. [M] (diff) plugins/agents-core/skills/execute-plan/references/final-steps.md:7 — "Run step 5.12 first" does not name `phase-loop.md`. Input: a coordinator compacted in step 6 re-reads only `final-steps.md` and runs 5.12 from the summary, without `revalidate.md` or the re-baseline procedure.
    Source: phase-2/review-quality.md (9)
