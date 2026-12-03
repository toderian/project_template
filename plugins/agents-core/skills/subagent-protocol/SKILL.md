---
name: subagent-protocol
description: "Multi-agent coordination protocol with status vocabulary, dispatch format, and two-stage review. Use when the user wants to dispatch subagents, coordinate multi-agent work, or review implementation output."
metadata:
  source: playbooks/skills/productivity/subagent-protocol.md
  pack: core
---

# Subagent Protocol

## Purpose

Define how agents dispatch, communicate with, and review subagent work. This is the authoritative reference for multi-agent coordination in any project using this template.

For writing good task briefs, see `agents-extras:github-triage` skill references/AGENT-BRIEF.md.

## When to dispatch subagents

An execute-task request always has a coordinating parent. Delegate repository inspection, tests,
implementation and repairs to scoped workers. The execution worker owns preparation, results,
commits and closeout inside its grant. Parent actions are dispatch, wait, status, adjudication and
owner decisions. This holds for one-file fixes and resumed runs. If a required worker is unavailable,
return one blocker with the latest checkpoint. For other questions choose direct response or
targeted research according to what the question needs.

## Status vocabulary

Every subagent must end its work with one of these statuses:

- **DONE**: task completed, all acceptance criteria met
- **DONE_WITH_CONCERNS**: task completed but the subagent has flagged doubts — parent evaluates concerns before proceeding
- **NEEDS_CONTEXT**: subagent lacks information to continue — parent provides context and re-dispatches
- **BLOCKED**: task cannot be completed as specified — parent must triage

Specialized subagents may add a domain verdict line such as `## Verdict: PASS | FAIL` or
`## Plan verdict: PROCEED | REVISE | BLOCKED`, but the top-level `## Status:` line must still use the
shared vocabulary above so parent workflows can route escalation consistently.

## Report format

Every subagent must end with a structured report block:

```
## Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED
## Summary: one-line description of what was accomplished or why progress stopped
## Concerns: (if DONE_WITH_CONCERNS) specific items the parent should evaluate
## Blocking on: (if NEEDS_CONTEXT or BLOCKED) what is needed to continue
## Files changed: list of files created or modified
## Not checked: what you skipped or could not verify, and any risk it leaves; `none` when nothing
```

## Artifacts as files, verdicts in chat

Anything longer than a verdict goes to a file and comes back as a path. The parent's context is the
scarce resource: it should hold the brief paths, the report paths, and the status blocks — never a
report body it opens or copies, a diff, or a test log (a reply that is the full report is saved by the hook).

- The dispatch prompt names the brief file to read and the report file as `Report: <path>`. The reply
  *is* the report, its status block ends with that `Report:` line, and the `SubagentStop` hook saves it
  there (`agents-core:execute-plan` references/briefs.md); the parent never retypes it.
- The parent passes paths forward (brief, diff package, prior report), not contents. A reviewer reads
  the diff file; it does not receive the implementer's report pasted into its prompt.
- A run that spans phases records its state in a file the execution worker maintains (see `agents-core:execute-plan`,
  references/run-state.md); a fresh session resumes from that file, not from chat history.

## Dispatch briefing format

When dispatching a subagent, the parent must construct a self-contained prompt with:

1. **Task description**: what to build or review, in concrete terms
2. **Acceptance criteria**: testable conditions that define done
3. **Scope fence**: files and directories the subagent may touch, and those it must not
4. **Personality**: which role card to follow (e.g. the `builder` personality (subagent-protocol skill, references/personalities/builder.md))
5. **Context files**: explicit list of files to read — not "read everything"
6. **Model and effort hint**: suggested model class and reasoning effort (see model selection below)

Do not assume the subagent inherits any context from the parent session. The briefing prompt is the sole data channel.

## Long jobs

A subagent that has to wait a long time for a job (a lab run, a matrix, a full suite) burns its
whole context on every poll, and its context only grows. So the parent coordinates completion:

- A subagent starts the job detached, with its log path and end line, and returns at once with
  `BLOCKED` and `Blocking on: job <name>, log <path>, done when <line>`.
- The execution worker arranges one completion notification. The parent waits on that notification and
  dispatches a fresh subagent with a small brief to read the result and take the next step.
- A step that needs several jobs gets one subagent per job result, not one subagent for the whole
  step. Brief it with paths, never with the history of earlier steps.

## Research dispatch

A question that needs facts from docs, APIs, source code, or the web goes to a background
`researcher` so the main thread keeps moving (inline: the researcher personality,
references/personalities/researcher.md). The brief names the question, the primary sources to prefer
(official docs, source, specs — not write-ups of them), and the report path:
`docs/resources/_reports/research/<YYYY-MM-DDTHHMMSS+ZZZZ>_<slug>.md` when `docs/resources/` exists,
otherwise the repo's own convention. The researcher cites every claim and says when a claim has no
primary source. Its reply is the short answer plus the path; durable conclusions graduate into
`docs/resources/` through `agents-tasks:distill-knowledge`.

## Escalation rules

- **DONE**: proceed to review
- **DONE_WITH_CONCERNS**: parent evaluates concerns — either accept or re-dispatch with clarification
- **NEEDS_CONTEXT**: parent answers the question and re-dispatches with additional context
- **BLOCKED**: parent must triage — provide more context, break the task down further, try a more capable model, or escalate to the human

Never re-dispatch with an identical prompt. If a subagent failed, change something before retrying.

Never ignore an escalation or force the same approach without changes.

## Fix loop

When a review returns `FAIL` or blocking findings, the parent runs at most **three** fix rounds per
slice, within the resolved gate allowance, then adjudicates. Consumed rounds survive resume and escalation. Each round hands the implementer the numbered open-findings list verbatim
(never a paraphrase, never the whole review) and is followed by a re-review scoped to those findings
and the fix diff only. A new finding a re-review raises outside those findings joins the loop only
when it is a `[C]` finding on a realistic input or an unmet acceptance criterion; any other gets
`Ruling: … — parked`. Peer re-runs for a push stamp add no fix rounds (`references/peer-check.md`
§"Push stamp in a required checkout").

| Round | Who | Prompt |
|---|---|---|
| 1–2 | the same implementer, resumed where the runtime allows; otherwise a fresh dispatch with the findings file | "Address findings 1..n; do not touch anything else." |
| 3 | a fresh implementer on the strongest model class | "A prior implementer attempted this slice twice; you own it now. Findings: …" |

At the cap the parent decides each open finding within its grant. The execution worker records a line the
next reader can audit:

```
Ruling: <finding> — <decision: fixed by assigned worker | accepted as-is | parked> — cost if wrong: <one clause>
```

A design line or `Ruling:` that accepts losing data or evidence (a dropped record, an overwritten
field, a skipped node), or that calls something on the changed path a "known gap", is not the
parent's to accept: it needs the owner's ruling in chat, quoted in the line. Without it the finding
stays open.

A failed required check or unresolved blocker at cap needs a decision, and the parent takes it. Preserve the
failing case, evidence and worktree. While the open findings shrink, the parent (or the supervisor) extends the fix
rounds itself within the run's repair ceiling and logs a `Decision:` line; once they stop shrinking it parks the item
and keeps working. More rounds are never an owner question.

## Escape ratchet

An external review finding that traces to no control (no checklist item, hook or test that should have
caught it) becomes one: add the checklist item, hook or test in the same change that fixes the finding,
and log the row where the repo keeps its review-escapes log (`agents-tasks:knowledge-base`
§"Review escapes log").

## Two-stage review

Review implementation in two stages, in order:

1. **Spec compliance**: does the diff satisfy the acceptance criteria from the task brief?
2. **Code quality**: maintainability, clarity, regressions, security

There is no point reviewing code quality if the implementation does not match the specification. If spec compliance fails, send back to the implementer before requesting a quality review.

The brief's `Stage: spec | quality | both` line selects what a `reviewer` runs. A small slice runs
both stages in one `Stage: both` reviewer (§"Review round"). When the parent owns the merge of
verdicts, the two stages may run as two parallel read-only reviewers on the same diff; a spec `FAIL`
still sends the slice back before quality findings are acted on.

### Review round

Size the round to the slice; every reviewer is independent, read-only and unseen by the others.

- **A small slice** (one concern, under ~150 changed lines, no security surface): one reviewer with
  `Stage: both`, the spec verdict first, then what breaks.
- **A docs-only slice** (docs, plans or run files, any size): the same single reviewer.
- **Any other slice:** two reviewers with different focus, in parallel: one checks the spec and
  acceptance criteria, one hunts for what breaks (tests that still pass with the fix reverted,
  failure paths, callers). Do not make every reviewer an attacker: without the spec it misses
  requirements the code never implements.
- **Security audit:** only when the slice touches auth, input parsing, secrets or an external boundary
  (network, subprocess or shell, file paths from input).
- **Re-review:** one reviewer reads the numbered findings and the fix diff only (§"Fix loop").
- **Final or task-end review:** one unanchored reviewer (goal, diff and consequence checklist; no plan
  or rulings) plus the peer with the anchored brief (§"Peer check"). When the peer is unavailable, an
  anchored reviewer replaces it and the report tells the owner; never skip it silently. Separate
  simplicity or architecture passes run only when the plan asks.

When independent dispatch is unavailable, the gate stays open. An authorized execution worker may select a compatible adapter.
More reviewers do not mean more fix rounds: verify each finding, then fix it or write a `Ruling:`.

### Skepticism directive for reviewers

The implementer's self-report may be incomplete or optimistic. Verify independently:

- read the actual diff, not the summary
- check each acceptance criterion against the code
- look for untested edge cases and silent regressions
- do not trust "all tests pass" without checking what the tests actually verify

## Peer check

When the checkout has enabled it (`at peer status` exits 0), a read-only second opinion comes from
the other agent CLI through `at peer run`: at the large-work gates the workflow skills name, or when
the user asks for a cross-check. It adds to the native review; its findings are evidence you verify,
and an unavailable peer blocks when the resolved policy or `at peer enable <cli> --required` requires it: then
exit 3 at a gate is BLOCKED (fix the setup; only the owner skips it). Procedure, exit codes and setup:
[references/peer-check.md](references/peer-check.md). The other CLI implements a run only when the owner
asks for it in that run: references/peer-check.md §"Peer implementer".

## Model selection

Guidance for choosing a subagent's model class and reasoning effort. You, the dispatching session,
set both on each dispatch; a value set on the dispatch outranks the role card's default.
Availability varies by platform: where a level does not exist, take the nearest one.

| Task type | Model class | Effort | Rationale |
|-----------|-------------|--------|-----------|
| Exploration, search, file lookup | Haiku | low | Low complexity, high volume |
| Mechanical implementation with detailed plan | Sonnet | low to medium | Plan provides all decisions |
| Implementation, multi-file integration | Opus | medium | Needs cross-file reasoning |
| Review of one phase, scoped re-review | Opus | high | Judgment on a bounded diff |
| Final review, security review | Opus | highest the model offers | Judgment-heavy, high stakes |
| Fix round 3 after two failed rounds | Opus | high | Fresh perspective on a slice that resisted two attempts |
| Hard planning, an open architecture decision | Fable | highest the model offers | The only dispatch that earns the top tier |

Fable is for the orchestrating session and for hard planning only. Name the model on every dispatch:
`inherit` hands a subagent whatever the parent runs, which puts reviewers on the top tier.

When the plan is specific enough (exact file paths, code snippets, acceptance criteria), cheaper models
and lower effort execute reliably. Raise effort before raising the model class when a dispatch came
back shallow rather than wrong.

## Recursive mitigation

Subagents should NOT load the full skill framework or read the root `AGENTS.md` operating contract. Their task brief is self-contained. This prevents:

- wasted tokens scanning irrelevant skills
- confused agents that lose focus on their narrow assignment
- context pollution from loading the full operating contract

The parent is responsible for including everything the subagent needs in the dispatch prompt.
