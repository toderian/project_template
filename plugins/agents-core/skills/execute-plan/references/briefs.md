# Dispatch prompts

Every prompt below is self-contained: the subagent inherits nothing from your session. Paths are
repo-relative. Replace `<…>`; delete lines that do not apply. Keep the prompt short — the brief file
carries the requirements, the prompt carries the contract. Every prompt names `Report: <path>`: the
reply is the full report, its status block ends with that line, and the stop hook saves it there.
Model hints name a role of the model policy: `at models resolve <role> [--variant V]` prints the provider, model
and effort (the plugin's `model-policy.json`, overridden by the repo's `.agents/model-policy.json`). Never `inherit`
or "the strongest available"; Fable only on a dispatch for a hard planning decision. A small slice runs on the
standard tier (Sonnet, medium effort); the top tier (Opus) is for planning, plan critique, final review, hard
debugging and fix round 3. Offensive-security work (authenticated probing, scanners) runs on Claude only:
`at models resolve offensive-security`.

## Architecture review (step 4, `plan-critic`, read-only)

```text
Task description: Review this approved implementation plan before execution.
Acceptance criteria:
- The plan fits the existing architecture and local patterns.
- Phase boundaries are independently committable and do not hide cross-phase dependencies.
- Test strategy is sufficient for the stated acceptance criteria.
- Resolved specs are classified as planned intent vs implemented evidence before code edits.
- Risks, migrations, rollout concerns, and compatibility constraints are identified.
- Acceptance criteria state outcomes, not activities; each `Cost: high` step has a `Needed-if:`, and
  a costly step whose outcome cheaper evidence already covers is flagged.
Scope fence: read-only; do not edit files.
Context files: <plan/task file>, affected source files, relevant tests, component docs if present.
Model hint: `at models resolve plan-critic`. Reply in at most 40 lines ending in this block:
## Status: DONE | DONE_WITH_CONCERNS | BLOCKED
## Architecture verdict: PROCEED | REVISE | BLOCKED
## Blocking findings: <count>, one line each
## Required plan changes: <one line each>
Report: docs/tasks_manager/_runs/<TASK-ID>/architecture-review.md
```

## Implementer (step 5.4, fresh `implementer`)

```text
Project: <one line: what this repo is and the command that runs its tests>.
Brief: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md — read this first; it is your full context.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/report.md
Scope fence: <files/dirs you may touch>. Nothing else. Do not commit or stage. Do not spawn subagents.
Do not read AGENTS.md, CLAUDE.md, or other skills.
Interfaces and rulings from earlier phases are in the brief's orchestrator notes; honour them.
Tests: <the failing tests to write first: input or state -> expected, in <test file>; see them fail, then implement>.
Examples: <input -> `<exact expected output line>`, one per observable behaviour. Give the exact output, not a description: in the model lab it decided pass or fail.>
Risk: <small | normal | risky>: <the trap: set -e, quoting, a caller that breaks, what must NOT change>.
Check: `<targeted test command>` (~<N> s) and `<build/lint check>`. Never the full suite.
A decision this brief doesn't make: stop and report NEEDS_CONTEXT instead of guessing.
Start the report with a ## Test plan before writing code: one row per behaviour in the phase checklist -> the single lowest layer that proves it -> test name(s); a test outside the plan needs a one-line reason; fixtures listed with expected size, one of 500 lines or more needs a reason.
Run the checks named in the brief and the tests of the files you touched, and record real output in the report. Do not run the whole test suite: the execution worker runs it once, before the commit. Do not start a command you expect to run longer than two minutes: name it in your reply and the execution worker runs it.
Model hint: `at models resolve implementer` (Sonnet, medium); `--variant risky` for Risk: risky, `--variant budget` for a
mechanical phase with exact Examples:, `--variant cross` for a cross-family implementer; round 3: `at models resolve escalation`.
End with the ## Status: block (DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED) and the Report: line.
```

Never paste the task file, prior reports, or the conversation into this prompt.

## Reviewer (step 5.6, `reviewer`, read-only, one per stage)

```text
Stage: spec | quality | both
Brief: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md — judge this phase by its own checklist under
"## This phase"; the task-wide acceptance criteria are context, verified after the last phase, so an
unmet criterion that belongs to a later phase is not a finding here.
Diff: docs/tasks_manager/_runs/<TASK-ID>/phase-N/diff.patch (BASE <rev> → working tree)
Size: docs/tasks_manager/_runs/<TASK-ID>/phase-N/size.md — each flagged file, fixture or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding, and a file that grew in a phase meant to shrink it is critical. An unjustified fixture or test-ratio flag is critical (FAIL), stricter than a code flag: bulk data growth has no logic to review. Also flag tests asserting one behaviour at several layers, and fixtures holding derived or copied data; every new or changed test must map to a Test plan row. (quality and both only)
Implementer report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/report.md — treat its claims as unverified.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt.
Global constraints: <work mode, autonomy, anything the phase must not break>
Model hint: `at models resolve reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/review-<spec|quality>.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Single reviewer (step 5.6, `reviewer`, read-only: a small phase in either mode, or reviewer 1 in small mode)

For reviewer 1 of two in small mode, replace "the only reviewer" with "one of two independent reviewers".

```text
Stage: both
You are the only reviewer of this phase. Verdict per item of the phase checklist first (met / not met,
one line each), then quality findings.
Brief: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md — the checklist under "## This phase" is the
spec; task-wide acceptance criteria are context, verified after the last phase.
Diff: docs/tasks_manager/_runs/<TASK-ID>/phase-N/diff.patch (BASE <rev> → working tree)
Size: docs/tasks_manager/_runs/<TASK-ID>/phase-N/size.md — each flagged file, fixture or test-ratio flag needs a reason in the checklist, a finding or the report; unexplained growth is a finding, and a file that grew in a phase meant to shrink it is critical. An unjustified fixture or test-ratio flag is critical (FAIL), stricter than a code flag: bulk data growth has no logic to review. Also flag tests asserting one behaviour at several layers, and fixtures holding derived or copied data; every new or changed test must map to a Test plan row.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt.
Model hint: `at models resolve reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/review.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Second reviewer (small mode, a phase that is not small, step 5.6, `reviewer`, read-only)

```text
Stage: quality
You are one of two independent reviewers of this phase; the other checks the phase checklist. Your
focus is what breaks: find it, do not confirm the design.
Diff: docs/tasks_manager/_runs/<TASK-ID>/phase-N/diff.patch (BASE <rev> → working tree)
Focus:
- each new or changed test or check: name the input that makes it fail for its bug class; flag a
  test that still passes with the fix reverted;
- failure paths: what is logged, persisted or published on error, before or after redaction; when
  one instance of a bad pattern is found, sweep the tree for the same pattern;
- every caller of a changed function and every path the change makes newly reachable.
Scope fence: read-only; do not edit files. Run tests only to check a specific doubt.
Model hint: `at models resolve reviewer --variant cross` (a cross-family second reviewer), else `at models resolve reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/review-2.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Security auditor (step 5.6, `security-auditor`, only when the phase touches auth, input parsing, secrets or an external boundary)

```text
Surface: <why this phase needs the audit: auth or sessions | input parsing | secrets | external boundary (network, subprocess or shell, file paths from input)>
Brief: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md
Diff: docs/tasks_manager/_runs/<TASK-ID>/phase-N/diff.patch
Scope fence: read-only; do not edit files.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/review-security.md
the ## Status / ## Verdict / ## Findings block first, each finding as a numbered [C|I|M] path:line — one line, then the detail; at most 40 lines.
```

## Fix round R (step 5.7)

Rounds 1–2 go to the same implementer (resumed where the runtime allows, otherwise a fresh dispatch
with the same prompt); round 3 is a fresh implementer on `at models resolve escalation` (Opus).

```text
Fix round <R> of 3 for phase N.
Open findings: docs/tasks_manager/_runs/<TASK-ID>/phase-N/findings-<R>.md — address every numbered item, nothing else.
Brief and scope fence are unchanged: docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md; earlier work: report.md, report-fix-*.md.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/report-fix-<R>.md
Prefer a fix that restructures or deletes over one that adds a flag, ref, effect, lock or retry; if you add one anyway, say in the report why the structure cannot absorb it.
Do not commit. Do not widen the scope; report NEEDS_CONTEXT if a finding cannot be fixed inside it.
Run the checks named in the brief and the tests of the files you touched, and record real output in the report. Do not run the whole test suite: the execution worker runs it once, before the commit. Do not start a command you expect to run longer than two minutes: name it in your reply and the execution worker runs it.
End with the ## Status: block and the Report: line.
```

Round-3 prefix: `A prior implementer attempted this phase twice; you own it now. Read the brief and
the findings file fresh; do not trust the earlier report sections.`

Structural prefix (replaces the round-3 prefix when rounds 1 and 2 each grew the same code file, per
`size-fix-1.md` and `size-fix-2.md`; also prefixes the final fix wave when the simplicity review
failed): `Two fix rounds each added code to <file>. Do not add another guard. Restructure so the
findings in findings-<R>.md hold by construction (fewer effects, flags and refs), keep every test
green, and report the before/after size line.`

`findings-R.md` is the concatenated numbered `[C|I|M] path:line — one line` items from the reviewer
replies, spec findings first, with the source review path after each item.

## Scoped re-review (after each fix round)

One `reviewer` for every stage's findings of the round, read-only (security findings go to the
`security-auditor` with the same prompt and `Stage: security`). It reads the findings and the fix diff
only, not the brief or the phase diff:

```text
Re-review round <R> for phase N. Stage: <both | security>.
Findings under review: docs/tasks_manager/_runs/<TASK-ID>/phase-N/findings-<R>.md
Fix diff: <git diff <sha or BASE> -- <scope fence>, written to phase-N/fix-<R>.patch>
Fix size: docs/tasks_manager/_runs/<TASK-ID>/phase-N/size-fix-<R>.md — say whether the fix removed or added code, and flag a guard added where a structural change was available.
Judge only whether each numbered finding is resolved without a new defect; do not reopen the whole diff.
Report: docs/tasks_manager/_runs/<TASK-ID>/phase-N/re-review-<R>[-security].md
per finding "<n>: resolved | open — one line", then the ## Status / ## Verdict / ## Findings block; at most 40 lines.
```

## Final review (step 7, `Stage: both`, anchored: the peer's brief, or `final-review-1.md` when no peer is enabled)

For the `reviewer` that replaces an absent peer, add the line `Also give the simplicity judgement:`
followed by the scope sentence of §"Final simplicity review" below, unless the plan asked for that
review separately.

```text
Stage: both
Task description: Review the completed execution of this approved plan as a whole.
Acceptance criteria:
- All plan/task acceptance criteria are satisfied.
- The implementation satisfies every accepted/planned spec source resolved for this task.
- Current-state claims rely only on implemented or evidence-backed partially-implemented specs, code,
  tests, or task history.
- Required checks pass and are meaningful for the changed behavior.
- Phase commits are scoped and do not include unrelated cleanup.
- No blocking regressions, security issues, or maintainability problems remain.
Context: <plan/task file>, docs/tasks_manager/_runs/<TASK-ID>/state.md (rulings are decisions, not defects),
docs/tasks_manager/_runs/<TASK-ID>/final/diff.patch (range <base_rev>..HEAD).
Size: docs/tasks_manager/_runs/<TASK-ID>/size.md (whole run; Flagged: lines need a reason, including fixture and test-ratio flags. An unjustified fixture or test-ratio flag is critical (FAIL), stricter than a code flag: bulk data growth has no logic to review. Redundant tests across layers are findings). One pass across all phases for tests duplicated between phases and fixtures duplicating each other; findings go into the one fix wave.
Consequence checklist: each item is answered in `## Evidence` as one line, or `n/a: <why>`:
1. every caller of a function whose signature, return values or errors changed;
2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);
3. every newly reachable path: what it writes, publishes, logs;
4. other paths in the same flow that can break the same invariant;
5. failure paths: what is logged or persisted, before or after redaction;
6. each new check or test: name the input that makes it fail for the bug class.
A consequence that breaks an invariant or loses data or evidence is critical.
Scope fence: read-only; do not edit files.
Model hint: `at models resolve final-reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/final-review-1.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Final review 2, unanchored (step 7, either mode, `Stage: both`, the final `reviewer`)

Reviewer 2 gets no plan, design, `Ruling:` lines or state file, so it cannot check conformance to
decisions that may themselves be wrong: it looks for what breaks. The execution worker supplies the goal sentence and reviewed range;
do not add context.

```text
Stage: both
Task description: <one sentence: the goal of the whole task>. Find what breaks.
Diff: docs/tasks_manager/_runs/<TASK-ID>/final/diff.patch (range <base_rev>..HEAD)
Consequence checklist: each item is answered in `## Evidence` as one line, or `n/a: <why>`:
1. every caller of a function whose signature, return values or errors changed;
2. the full behaviour of helpers the change starts relying on (fallthrough and default branches);
3. every newly reachable path: what it writes, publishes, logs;
4. other paths in the same flow that can break the same invariant;
5. failure paths: what is logged or persisted, before or after redaction;
6. each new check or test: name the input that makes it fail for the bug class.
A consequence that breaks an invariant or loses data or evidence is critical.
Scope fence: read-only; do not edit files.
Model hint: `at models resolve final-reviewer --variant cross` (cross-family), else `at models resolve final-reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/final-review-2.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Final simplicity review (step 7, `Stage: simplicity`, only when the task or plan asks for it, read-only)

```text
Stage: simplicity
Task description: Review the completed execution of this approved plan for avoidable complexity.
Judge only avoidable complexity: duplicated wiring, guards coordinating other guards, abstractions with one caller, files that grew in a phase meant to shrink them, one behaviour tested at several layers, near-duplicate cases, fixtures that copy derived data. Tag each finding delete | shrink | reuse | yagni. Verdict FAIL when a flagged file, fixture or test ratio has no justification in the task file, the run ledger or the reports, or when the code net exceeds a Shape: line the plan states.
Context: <plan/task file>, docs/tasks_manager/_runs/<TASK-ID>/state.md, docs/tasks_manager/_runs/<TASK-ID>/final/diff.patch (range <base_rev>..HEAD).
Size: docs/tasks_manager/_runs/<TASK-ID>/size.md
Scope fence: read-only; do not edit files.
Model hint: `at models resolve final-reviewer`.
Report: docs/tasks_manager/_runs/<TASK-ID>/final-review-simplicity.md
the ## Status / ## Verdict / ## Findings block first, then ## Evidence; at most 40 lines.
```

## Adjudication line (step 5.8)

Recorded in `state.md`, one per finding left open at the cap:

```text
Ruling: <finding, ≤ 1 line> — <fixed by assigned worker | accepted as-is | parked: <why>> — cost if wrong: <one clause>
```
