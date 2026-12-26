# Dispatch prompts

A subagent inherits nothing from your session. The prompt text lives in code and in files, never in your
context: `at task phase start|package|verdicts` write one prompt file per dispatch under
`docs/tasks_manager/_runs/<TASK-ID>/phase-N/` and print its path. The prompt functions `implementer_prompt`,
`reviewer_prompt`, `security_prompt` and `final_prompt` in `agents-core/lib/task_run.py` are the only copy of that
text; without `agents-tasks`, write the same lines by hand from them. Every brief asks for a reply within the reply cap (15 lines) and points at the plan, task or state file by path and heading, never pasted text. The report contract (`Report:` versus
`Report path:`, the status block, the short reply) is defined once in `agents-core:subagent-protocol`.

## Prompt files

| Written by | File | Dispatch to | Reply |
|---|---|---|---|
| `start` | `prompt-implementer.md` | `implementer` | writes `phase-N/report.md`, replies in at most 15 lines |
| `package` | `prompt-reviewer.md` (`Stage: both`), `prompt-reviewer-spec.md`, `prompt-reviewer-quality.md`, `prompt-reviewer-peer.md`, `prompt-security-auditor.md` | `reviewer`, `security-auditor`, or `at peer run --role reviewer --brief <file>` for the peer: one per review the policy requires | the reply is the report, saved to the path `package` prints |
| `verdicts` | `findings-R.md`, `prompt-implementer-R.md` | `implementer` (fix round R; a round 3, where the gate allows it (below), on `at models resolve escalation`) | appends a `## Fix round R` section to `report.md` |
| `package --fix R` | the same names with `-R` appended (`prompt-reviewer-R.md`, `prompt-security-auditor-R.md`) | the same roles (scoped re-review) | `re-review-R.md`, `re-review-R-security.md` |

The dispatch prompt is one line: `Follow <prompt file>.` plus, for a reviewer, the `Report: <path>` line with the path `package` prints. A routine role on `opus` also gets the line `Opus reason: <why>` (`agents-core:subagent-protocol`). Never paste the task file, prior reports or the conversation into it. Model per role:
`at models resolve <role> [--variant V]` (table: [runtime-claude.md](runtime-claude.md) §"Model hints"); never
`inherit` or "the strongest available". Offensive-security work runs on Claude only:
`at models resolve offensive-security`.

## Notes for the implementer

Pass these to `at task phase start --note` (or add them under `## Orchestrator notes` of a hand-written brief; a
hand-written brief passes `at task brief --check <file>` before its dispatch):

- `Tests: <the failing tests to write first: input or state -> expected, in <test file>>`.
- `Examples: <input -> exact expected output line, one per observable behaviour>`. Give the exact output, not a
  description: in the model lab it decided pass or fail.
- `Risk: <small | normal | risky>: <the trap: set -e, quoting, a caller that breaks, what must NOT change>`.
  Resolve the model with `--variant risky` only when the trap is data loss or crash safety, `--variant budget` for a mechanical phase with exact
  `Examples:`, `--variant cross` for a cross-family implementer.
- Every brief carries: One module or question per thread. Write findings to the result file as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.
- `Check: <targeted test command> (~N s)`. Never the full suite: it runs once per task, in the final round (a
  phase marked `Suite: required` runs it before its commit). A fix-round brief, `prompt-implementer-R.md` included,
  names only the tests of the fix; `at task brief --check` rejects a whole-suite `Check:` there.
- A brief that runs a suite (the execution worker's) names the command exactly as it last ran green, from
  `checks.log`, the prior reply or the repo's runbook, with its image, mounts, environment and extra packages, and
  never "as before": a worker rebuilds a recipe from memory and gets it wrong. A resource the task gives to one
  holder at a time (one full suite per host, one lab node) goes through `at lease run <resource> -- <command>`, so a
  parallel lane or another session waits for it too. `at task brief --check` names both gaps.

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

## Fix prompts (step 5.7)

`findings-R.md` is the concatenated numbered `[C|I|M] path:line — one line` items from the reviewer replies, spec
findings first, with the source review path after each. Rounds 1–2 go to the same implementer (resumed where the
runtime allows, otherwise a fresh dispatch with the same prompt). A round 3 exists where a committed review policy
sets the phase `fix_cap` to 3, or as a round past the cap, which only `at task run` grants; a run you coordinate
yourself adjudicates at the cap. It is a fresh implementer on `at models resolve escalation`. The structural prefix is not written by `verdicts`: when rounds 1 and 2 each grew
the same code file (per `size-fix-1.md` and `size-fix-2.md`), or the simplicity review failed, put it at the top of
the round-3 prompt:

```text
Two fix rounds each added code to <file>. Do not add another guard. Restructure so the findings in
findings-<R>.md hold by construction (fewer effects, flags and refs), keep every test green, and report the
before/after size line.
```

## Final prompts (step 7)

The peer's brief is generated, never worded by hand: `at peer brief --goal "<one sentence>" --criteria <task or plan
file> --out <run folder>/final-peer-brief.md` writes the range from the merge-base to `HEAD`, the goal, the fixed
Relevance line (changed files the goal does not need), the rule that a `[C]` needs a reproducing input, and the
consequence checklist. No command writes the native reviewer's prompt. Its anchored form is `final_prompt(k=1)` in `task_run.py`: `Stage: both`, the goal, the
plan or task file, `state.md` (rulings are decisions, not defects), `git diff <base_rev>..HEAD`, the run's `size.md`, the acceptance criteria (`FINAL_CRITERIA`), the consequence checklist below, the report path
(`final-review-peer.md`, or `final-review-1.md` when a `reviewer` replaces the peer; add the simplicity scope
`SIMPLICITY_SCOPE` in that case). Model: `at models resolve final-reviewer`. A `Stage: simplicity` pass uses
`final_prompt(k="simplicity")`.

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

## Adjudication line (step 5.8)

Recorded in `state.md`, one per finding left open at the cap:

```text
Ruling: <finding, ≤ 1 line> — <fixed by assigned worker | accepted as-is | parked: <why>> — cost if wrong: <one clause>
```
