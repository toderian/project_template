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
While dispatch-first mode is on, `agents-core:dispatch-first` decides instead.

Another live session in this repository, or a commit you cannot explain: `at sessions`, then
[references/other-sessions.md](references/other-sessions.md). Its message is never the owner's approval.

## Status vocabulary

Every subagent must end its work with one of these statuses:

- **DONE**: task completed, all acceptance criteria met
- **DONE_WITH_CONCERNS**: task completed but the subagent has flagged doubts — parent evaluates concerns before proceeding
- **NEEDS_CONTEXT**: subagent lacks information to continue — parent answers in the same thread, re-dispatching only when the thread is gone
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

- The dispatch prompt names the brief file to read and the report file as `Report: <path>`: repo-relative, beginning
  `docs/tasks_manager/_runs/` or `docs/_plans/_runs/` (no ledger: `docs/_plans/_runs/<slug>/phase-N/review.md`); an
  absolute path is not saved, and a missing file means `agents-core:execute-plan` references/runtime-claude.md
  §"Failure handling". The reply
  *is* the report, its status block ends with that `Report:` line, and the `SubagentStop` hook saves it
  there; the parent never retypes it. When the hook confirms the save and asks for the short form, reply
  again with at most 12 lines (status, verdict, counts, blocking finding titles) ending `Saved: <path>`; never a
  second `Report:` line. A prompt naming `Report path: <path>` instead: write the report there and reply in at
  most 15 lines ending with the status block. This section and "Report format" are the only definition of the
  report contract; prompts and briefs point here.
- Reply cap: a short reply is at most 15 lines or about 1.5k characters, for every subagent type. It never limits
  a saved report (a reviewer's report file keeps its own length). In a session with an armed run guard or in
  dispatch-first mode, the `SubagentStop` hook saves a longer reply whole and sends the subagent back once for the
  short form ending `Saved: <path>` (role types: status, verdict, that line). The second stop passes, a longer reply
  saved first. A reply that cannot be saved (failed save, no agent id) passes whole
  ([references/dispatch-details.md](references/dispatch-details.md) §"Over-cap replies": where it is saved). This
  bullet is the only definition of the cap; cards and briefs point here.
- The parent passes paths forward (brief, diff package, prior report), not contents. A reviewer reads
  the diff file; it does not receive the implementer's report pasted into its prompt.
- A run that spans phases records its state in a file the execution worker maintains (see `agents-core:execute-plan`,
  references/run-state.md); a fresh session resumes from that file, not from chat history.

## Dispatch briefing format

Before writing a dispatch prompt, read [references/dispatch-details.md](references/dispatch-details.md) §"Dispatch
briefing format", and §"Implementer brief" for a hand-written implementer brief.

## Long jobs

A subagent that has to wait a long time for a job (a lab run, a matrix, a full suite) burns its
whole context on every poll, and its context only grows. So the parent coordinates completion:

- A subagent starts the job detached (`at job run --name N -- <cmd>`; the parent waits with `at job wait N`,
  Bash `timeout: 600000`), with its log path and end line, and returns at once with
  `BLOCKED` and `Blocking on: job <name>, log <path>, done when <line>`.
- The parent waits once (a subagent: the longest timeout the harness allows; a job: `at job wait`, which ends
  itself at 170 s in Claude Code and 540 s elsewhere, so wait again on exit 124) and never polls a running job:
  `agents-core:execute-plan` references/context-budget.md §"Waiting and status reads".

Read [references/long-jobs.md](references/long-jobs.md) before briefing any work that needs a long job, and when a
job's completion notification arrives.

## Research dispatch

A question that needs facts from docs, APIs, source code, or the web goes to a background
`researcher` so the main thread keeps moving (inline: the researcher personality,
references/personalities/researcher.md).
Read [references/research-dispatch.md](references/research-dispatch.md) before researching or briefing, and when the reply arrives.

## Escalation rules

- **DONE**: proceed to review
- **DONE_WITH_CONCERNS**: parent evaluates concerns — either accept or re-dispatch with clarification
- **NEEDS_CONTEXT**: parent answers the question in the same thread, re-dispatching with additional context only when the thread is gone
- **BLOCKED**: parent must triage — provide more context, break the task down further, try a more capable model, or escalate to the human

Never re-dispatch with an identical prompt. If a subagent failed, change something before retrying.

Never ignore an escalation or force the same approach without changes.

## Fix loop

When a review returns `FAIL` or blocking findings, the parent runs **two** fix rounds per slice, within the
resolved gate allowance. Rounds past the cap exist only under `at task run`, at level `decide` or `full`, one
by one, while the blocking count reached a new minimum within the last two, up to the repair ceiling
(default: cap plus two). A run the parent coordinates itself adjudicates at the cap. Consumed rounds survive resume and escalation. Findings of all reviewers and the peer are merged by site (file and line), never by class, each distinct failing
input kept, and one round fixes them all. Each round hands the implementer the numbered open-findings list verbatim
(never a paraphrase, never the whole review; its `Check:` line is scoped to the fix, never the full suite) and is followed by a re-review scoped to those findings
and the fix diff only. A new finding a re-review raises outside those findings joins the loop only
when it is blocking (below); any other gets `Ruling: … — parked`. Peer re-runs for a push stamp add no
fix rounds (`references/peer-check.md` §"Push stamp in a required checkout").

**Blocking set.** A reviewer tags each finding's origin right after the severity: `(diff)` the changed
lines cause it, `(adjacent)` it sits in code the change relies on but does not change, `(pre-existing)`
it was there before. An untagged finding counts as `(diff)`. A finding blocks only when its origin is
`(diff)` and it is a `[C]` finding, an unmet acceptance criterion or a failed required check. A `FAIL`
review with no such finding keeps its verdict: all its findings block. Every other finding is a
follow-up: it never enters the fix loop and never fails the gate. `at task run` writes follow-ups to
`phase-N/followups.md` (`final/followups.md` for the final review); a hand-run coordinator keeps the
same file. Closeout files each one that still holds as a task or an inbox idea.

Before dispatching a fix round, read [references/dispatch-details.md](references/dispatch-details.md) §"Fix rounds": who
takes it and with which prompt.

At the cap the parent decides each open finding within its grant. The execution worker records a line the
next reader can audit:

```
Ruling: <finding> — <decision: fixed by assigned worker | accepted as-is | parked> — cost if wrong: <one clause>
```

A design line or `Ruling:` that accepts losing data or evidence (a dropped record, an overwritten
field, a skipped node), or that calls something on the changed path a "known gap", is not the
parent's to accept: it needs the owner's ruling in chat, quoted in the line. Without it the finding
stays open. A failing baseline or check stays on record; the same quoted ruling is the only way to accept the
loss.

At a cap or ceiling the run records a `Ruling:`, files follow-ups and continues; it parks an item only when it is owner-only.
A `[C]` whose acceptance loses data or evidence, inside an acceptance criterion or not, is the owner's.
Preserve the failing case, evidence and worktree, file each open finding as a follow-up task, park a phase
whose required criterion still fails and keep working. The ceiling and its policy key:
`agents-core:execute-plan` references/scripted-driver.md §"Scripted resume and objective budgets".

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

When the parent owns the merge of
verdicts, the two stages may run as two parallel read-only reviewers on the same diff; a spec `FAIL`
still sends the slice back before quality findings are acted on.
When you set a reviewer brief's `Stage:` line, read [references/dispatch-details.md](references/dispatch-details.md)
§"Review stages".

### Review round

Size the round to the slice; every reviewer is independent, read-only and unseen by the others.

- **A small slice** (one concern, under ~150 changed lines, no security surface): one reviewer with
  `Stage: both`, the spec verdict first, then what breaks.
- **A docs-only slice** (docs, plans or run files, any size): the same single reviewer.
- **Any other slice:** two reviewers with different focus, started in one message with the peer and the checks
  where the gate requires them; no commit until every reply is in. A reviewer that does not reply is dispatched once
  more, then parks that gate only (no repair opens on partial reports): one checks the spec and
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
checks in references/dispatch-details.md §"Skepticism directive for reviewers", read before briefing a reviewer
or judging its reply.

## Peer check

When the checkout has enabled it (`at peer status` exits 0), a read-only second opinion comes from
the other agent CLI through `at peer run`: at the large-work gates the workflow skills name, or when
the user asks for a cross-check. It adds to the native review; its findings are evidence you verify.
`agents.peerRequired` decides what an unavailable peer (exit 3) means: `true` (`at peer enable <cli>
--required`), or a provider the resolved policy requires, makes the gate BLOCKED (fix the setup; only the
owner skips it); `warn`, the default where a peer is listed, prints a `WARN` line and the gate goes on;
`false` is silent. When the calling CLI is the only one listed, a fresh read-only session of that CLI
stands in (self-peer); it satisfies only the generic `peer` provider, never a provider a policy names.
Procedure, exit codes and setup: [references/peer-check.md](references/peer-check.md). The other CLI
implements a run only when the owner asks for it in that run: references/peer-check.md §"Peer implementer".

## Model selection

The model policy decides which provider, model and reasoning effort each role runs on. Read it,
never guess it: `at models show` prints every role, `at models resolve <role> [--provider P]
[--variant V]` one role. The plugin ships the policy; a repo overrides any key in
`.agents/model-policy.json`. You, the dispatching session, set both values on each dispatch; a value
set on the dispatch outranks the role card's default, which is the policy's Claude value for that role.

Before every spawn, decide by references/dispatch-details.md §"Before you spawn": whether to spawn at all, then the
role, then the cheapest model that fits the work.

`opus` on an implementer, execution worker, reviewer or researcher needs a line `Opus reason: <why>` in the prompt; a
hook refuses the call without it. Valid reasons: references/dispatch-details.md §"Opus on a routine role".

Name the model on every dispatch: `inherit` hands a subagent whatever the parent runs, which may be a
top-tier model reserved for the orchestrating session.

A dispatch that a usage or rate limit stops (it returns the limit message, often with no tool call made) is
re-dispatched once on `at models resolve <role> --fallback`: the same provider's next model, stronger first. A limit
is per model, so the same model fails again until it resets. Log the switch in the run state; exit 1 means the
provider has no other model, and the work waits for the reset or goes to the owner.

The `frontier` tier sits above `top` and no role resolves to it. Use it only when the owner asks for it, in the
conversation or in the task file ("use frontier", "use the strongest model", a model name of that tier):
`at models resolve <role> --tier frontier`, for the dispatches the owner named. A hard problem alone is not a
request: raise the effort, then use `escalation`, and say in the report when you think `frontier` would help.

Raise effort before raising the model class when a dispatch came
back shallow rather than wrong.
Before choosing a cheaper model or a lower effort, read references/dispatch-details.md §"Cheaper models and effort".

## Recursive mitigation

Subagents should NOT load the full skill framework or read the root `AGENTS.md` operating contract. Their task brief is self-contained. Why: references/dispatch-details.md §"Recursive mitigation".

The parent is responsible for including everything the subagent needs in the dispatch prompt.
