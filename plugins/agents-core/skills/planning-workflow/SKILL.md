---
name: planning-workflow
description: "Seven-step pre-implementation planning workflow with a five-axis adversarial critique rubric, including tracer-bullet vertical slicing for plans built from a PRD. Use when the user wants to plan a non-trivial change before writing code, break a PRD into implementation phases, or mentions \"tracer bullets\"."
metadata:
  source: playbooks/skills/productivity/planning-workflow.md
  pack: core
---

# Planning Workflow

## Purpose

Produce a small, well-grounded plan before implementation so the wrong solution gets caught before any code is written.

Use this for any change that touches multiple files, has multiple plausible approaches, or where scope needs to be bounded explicitly. Skip it for one-line fixes or single-file edits with an obvious shape.

## The seven steps

| Step | Name | Output |
|---|---|---|
| 1 | Problem statement | why, scope, success criteria |
| 2 | Scope check | file estimate and a halt rule |
| 3 | Existing solutions | what already exists, in the codebase and the world |
| 4 | Minimal path | smallest change that gets there |
| 5 | Adversarial critique | plan reviewed against the plan-critique rubric |
| 6 | Decomposition | break into trackable units if multi-phase |
| 7 | Plan output | written file the implementer can follow |

### 1. Problem statement

Capture three things:

- **Why** the change is needed — the underlying problem, not the surface request
- **Scope** boundary — what is IN, what is explicitly OUT
- **Success criteria** — how anyone can tell when this is done

A problem statement without explicit OUT-of-scope items is incomplete. Most scope creep starts with an empty OUT list.

When the why, the boundary, or the success criteria depend on decisions only the user can make,
run the `agents-core:grilling` skill first and plan from its answers.

### 2. Scope check

Estimate the number of files affected. If during planning the count climbs past 1.5x the initial estimate, halt and re-scope before continuing. Scope creep caught at plan time is cheap. Caught at review time it is not.

### 3. Existing solutions

Look first, build second:

- **Codebase** — grep and glob for similar patterns, conventions, or prior implementations
- **Outside** — search for libraries, RFCs, or reference implementations from authoritative sources
- **Document what was searched** even when nothing turned up — proves the work was done and lets the next reader skip the same search

The single most common plan defect is "build something that already exists."

### 4. Minimal path

Design the smallest change that achieves the goal:

- which files must change, which can stay
- what order they should change in, and which parts start together: only a part that needs another's output
  to begin waits for it; sharing files orders the merge, not the start. A plan of two or more phases states its
  waves in one line, `Execution: parallel (waves: 1: P1, P2; 2: P3)` or `Execution: sequential — <reason>` (the
  start rule and line format: `agents-tasks:task-ledger` references/todo-convention.md §"Planning parallel work")
- what can be deferred to a follow-up without breaking the immediate outcome

Default to subtraction. Every new file, abstraction, or dependency needs a reason.

### 5. Adversarial critique

For a large or important plan, settle its central choice by debate first: run `agents-core:colloquium`
on the question the rest of the plan hangs on, and write the judge's decision and dissent into the
plan. A plan is large or important when it has three or more phases, touches more than one repo, is
hard to reverse, or the owner calls it important. The critique below then scores the plan that came out.

Run the plan through the rubric in the `agents-core:planning-workflow` skill (references/plan-critique.md). The reviewer scores it on five axes (assumption audit, scope creep, existing solutions, minimalism, uncertainty), then issues PROCEED, REVISE, or BLOCKED. Plans below the PROCEED threshold are revised, not waved through.

Dispatch an independent `plan-critic` for formal review. When planning belongs to an execute-task
thread, its execution worker records the reservation and verdict. Before dispatch use
`at task objective critique <id> --scope <stable-scope> --plan <plan-file>`. Record the result with
`at task objective verdict <id> --scope <stable-scope> --verdict <verdict> --ruling <decision>`.
Unchanged evidence reuses the recorded verdict. REVISE permits one more critique on a changed plan.
At exhaustion retain its blockers and ask for disposition. Record any explicitly authorized finite
extension with `at task objective extend`. A successor continuing the same outcome links to its
predecessor with `at task objective link <successor> <predecessor> --reason <why>` and carries
consumed allowance and rulings. Keep unrelated outcomes separate. For discussion-only planning,
a critique in chat carries the same scope and bound. The separate spec workflow retains its own cap.

For a plan of large or high-risk work, also send the critique brief to the other agent CLI when the checkout enabled it: `at peer run --role plan-critic`, per `agents-core:subagent-protocol` §"Peer check".

### 6. Decomposition

If the plan covers multiple independent slices, break them into trackable units. Use `agents-tasks:prd-to-todos` (for `docs/tasks_manager/_todos/`) or `agents-extras:prd-to-issues` (for GitHub). Each slice should be independently shippable. Give each phase an expected shape — which files shrink, a rough ceiling on new code lines — as a `Shape:` line under its heading; `agents-core:execute-plan` measures every review point against it.

### 7. Plan output

Write the plan to a durable location:

- ephemeral / discussion-stage plans → keep in the conversation
- plans that will outlive a session → `docs/_plans/<slug>.md`, or attach to a task file under its `Phases` section per `todo-convention.md`

**From a PRD.** When the input is a PRD (issue, file, or pasted), the plan's phases are tracer-bullet
vertical slices, each cutting through every integration layer end to end, per
[references/vertical-slicing.md](references/vertical-slicing.md). Put the durable architectural
decisions (routes, schema shape, key models, auth approach, service boundaries) in a header every
phase can reference; show the user the phase list with the user stories each covers and let them
merge or split before writing `docs/_plans/<slug>.md`. Fewer, thicker slices beat many thin ones.

## Required plan sections

Every written plan contains, at minimum:

1. **Why + scope** — the problem and the in/out boundary
2. **Existing solutions** — what was searched, what was found
3. **Minimal path** — the smallest set of changes
4. **Risks and unknowns** — what might go wrong
5. **Critique history** — verdicts received and resolutions

## When to skip

Skip the formal workflow for changes that are:

- single-file, under ~50 lines
- mechanical (rename, typo fix, dep bump)
- already covered by an existing plan or task

Skipping is fine. Skipping silently when the change is non-trivial is not.
