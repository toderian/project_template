---
name: colloquium
description: "Settle one judgment call by debate: three to five subagent seats argue fixed, opposed positions over two rounds with evidence, then a separate judge writes the decision and keeps the dissent. Use when planning a large, multi-repo, hard-to-reverse or owner-marked important task, when scope narrows and a branch needs a keep-or-cut ruling, when review findings need triage before a fix round, when a run would otherwise stop on a question it is authorised to decide, or when the user asks for a debate, a panel or a colloquium."
metadata:
  pack: core
---

# Colloquium

## Purpose

One agent reviewing its own plan anchors on it, and N copies of one reviewer share its blind spots.
A **colloquium** puts the question to **seats** that must disagree: each holds a fixed position, sees
different material, and has to back every claim with evidence. A **judge** who held no seat decides.

It settles judgment calls: which design, how much scope, keep or cut, fix or accept. A question a
command can answer (does it build, is it imported, do tests pass) goes to the command, and a claim
about how code behaves goes to a run of that code. A colloquium costs seven or more dispatches, so
it replaces review rounds on the same question; it is never added on top of them.

## Process

### 1. Frame the question

Write a **brief** every seat receives unchanged:

- **Question** — one sentence that a single decision line can answer. Split a compound question
  into separate colloquia or pick the one the rest depend on.
- **Constraints** — the task's OUT-of-scope list, owner rulings, compatibility and deadline limits.
  A position that breaks a constraint is void, so seats argue inside them.
- **Evidence pack** — paths to the code, plan, diff or findings under debate. Paths, not excerpts:
  seats read the source themselves.
- **Reply format** — the one in step 3.

Done when a stranger could answer the question from the brief with "we do X".

### 2. Seat the panel

Three seats by default, five at most. Each seat is a fresh read-only subagent dispatched per
`agents-core:subagent-protocol`, model and effort from `at models resolve plan-critic`.

| Seat | Position it must argue |
|---|---|
| **Minimalist** | The smallest thing that meets the success criteria. Everything else is cut or deferred. |
| **Advocate** | The proposal as drafted is right; names what each cut would cost. |
| **Breaker** | How the leading option fails in production: load, partial failure, operator error, the next change. |
| **Outsider** (optional) | The person the result is for: user, operator, auditor, lawyer, security reviewer. Name one. |
| **Peer** (optional) | The other agent CLI, when `at peer status` exits 0: `at peer run --role plan-critic` with the brief. A second model family breaks agreement that comes from shared training. |

Two rules make the seats independent:

- **One seat is blind.** The Minimalist gets the brief without the drafted plan or your reasoning,
  so one position is formed from the problem alone.
- **Positions are assigned, not chosen.** A seat argues its position even where it would privately
  agree with another; conceding is allowed only in round 2 and only to evidence.

For keep-or-cut on a branch, the seats are Minimalist (cut), Advocate (keep) and Breaker (what
breaks either way). For finding triage, the Advocate defends each finding as real and the Breaker
tries to explain it away; a finding stands only with a reproducing input or a quoted line.

Done when every seat has a position line and the blind seat's brief contains no draft.

### 3. Round 1: openings

Dispatch all seats at once. No seat sees another's reply. Each returns at most 15 lines:

```
Position: <one sentence>
Claims:
1. <claim> — Evidence: <path:line | command and its output | citation>
…(at most 5)
Would change my mind: <the observation that would>
```

A claim without evidence is dropped before round 2; tell the judge how many were dropped per seat.

Done when every seat has replied in the format.

### 4. Round 2: rebuttals

Send each seat the other seats' surviving openings verbatim (continue the same subagent where the
harness allows it; otherwise a fresh one with its own opening attached). For each opposing claim
the seat answers **concede**, **refute** (with evidence) or **hold** (why the evidence does not
reach its position), then names the strongest claim made against it.

Two rounds is the whole debate. A third round re-argues the second; what is still contested after
two is dissent, and dissent is an output.

Done when every opposing claim has one of the three answers from every seat.

### 5. Judge

Dispatch a fresh subagent that held no seat and did not write the proposal. It gets the brief and
both rounds, and returns:

```
Decision: <one option, stated so it can be executed>
Because: <the surviving claims that carry it, by seat and number>
Conceded: <claims every seat accepted>
Dissent: <the strongest position that lost, and what would prove it right>
Owner questions: <only what the constraints do not let the panel decide>
```

The judge picks one option. A blend is allowed only when a seat proposed it and it survived
rebuttal; a compromise nobody argued for has been tested by nobody.

Done when the decision line names one option and the dissent line is not empty.

### 6. Record and act

- Write the judge's block into the plan's **Critique history**, the task file, or `_runs/<ID>/`
  when a run is open. The dissent line goes with it: it is the first place to look if the decision
  goes wrong.
- Apply the decision to the plan or branch in the same turn.
- Put `Owner questions` to the owner with `agents-core:ask`. In a run the owner authorised to
  decide such questions, the decision stands, is logged with its dissent, and the run continues.

Done when the decision is on disk and the artifact it ruled on has changed to match.

## Quality bar

- The question has one sentence and the decision has one option.
- One seat never saw the draft.
- Every surviving claim cites a path, an output or a source.
- Two rounds, one judge, no reruns on the same question unless the evidence pack changed.
- The dissent is recorded next to the decision.
