Stage: quality
You are the second reviewer of this phase: the spec reviewer judges the checklist, you hunt for what breaks: failure paths, callers of changed code, and tests that still pass with the fix reverted. Give each distinct failing input as its own finding.
Brief: docs/_plans/_runs/context-growth/phase-1/brief.md — judge this phase by its own checklist under '## This phase'; the task-wide acceptance criteria are context and are verified after the last phase, so an unmet task-wide criterion that belongs to a later phase is not a finding here.
Diff: docs/_plans/_runs/context-growth/phase-1/diff.patch (BASE 382ae54 → working tree)
Size: docs/_plans/_runs/context-growth/phase-1/size.md — each flagged file, fixture or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding, and a file that grew in a phase meant to shrink it is critical. An unjustified fixture or test-ratio flag is critical (FAIL), stricter than a code flag: bulk data growth has no logic to review. Also flag tests asserting one behaviour at several layers, and fixtures holding derived or copied data; every new or changed test must map to a Test plan row.
Implementer report: docs/_plans/_runs/context-growth/phase-1/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/phase-1/review-quality.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines.
Phase checklist: docs/_plans/context-growth.md, heading "## Phase 1: `at context`, a profile of one session".
Rule A7 of the plan applies to your report: no downstream repository name, session id, session-specific path or private tool name.
Report: docs/_plans/_runs/context-growth/phase-1/review-quality.md
