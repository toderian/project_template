# Dispatch details

## Dispatch briefing format

When dispatching a subagent, the parent must construct a self-contained prompt with:

1. **Task description**: what to build or review, in concrete terms
2. **Acceptance criteria**: testable conditions that define done
3. **Scope fence**: files and directories the subagent may touch, and those it must not
4. **Personality**: which role card to follow (e.g. the `builder` personality (subagent-protocol skill, references/personalities/builder.md))
5. **Context files**: explicit list of files to read — not "read everything"
6. **Model and effort hint**: suggested model class and reasoning effort (see `SKILL.md` §"Model selection")
7. **Thread limits**: One module or question per thread; a follow-up on the same module goes to the same thread. Write findings to the result file as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.
8. **Shared resources**: the lease name of each resource another session may use (a lab container, a shared checkout, the full suite) and the wait the subagent may spend on it: `at lease run <resource> --for <TASK-ID> --ttl <minutes> --wait <minutes> -- <command>`

Do not assume the subagent inherits any context from the parent session. The briefing prompt is the sole data channel.

## Implementer brief

A brief for an implementer that no command generated also carries one labelled line each for `Scope fence:`,
`Out of scope:`, `Delete:` (the code, tests and fixtures the change makes obsolete, or `none`), `Size:` (the added
lines you expect, runtime and tests apart), `Check:` (the targeted test command) and `Report:`. With `agents-tasks`,
`at task brief --check <file>` lists the lines a brief lacks and exits 1; dispatch after it prints `ok`. The
`Delete:` and `Size:` lines are what the report's `git diff --stat` is read against: a diff far over `Size:` or a
superseded module still in the tree is a finding before any review.

## Before you spawn

Decide in this order. The first line that fits wins.

1. **No subagent.** The answer is in context, or takes a few tool calls. One dependent chain of steps also stays in
   one thread: splitting it costs more and loses context.
2. **A role card fits.** Use the card and the model its role resolves to (table below).
3. **No card fits.** Name the model yourself, by the work and not by the model you run on:

| Work | Claude model | Why |
|---|---|---|
| Read-only or mechanical, scope stated, result cheap to check: find files or symbols, inventory, extract from named pages, triage a log | `haiku`, effort `medium` | At `low` it may skip searches and stop early |
| Web research, synthesis of several sources, a normal multi-file change | `sonnet`, effort `medium` | Weighs sources and marks what it could not confirm |
| Ambiguous judgment, architecture, a root cause still unknown after one attempt, or an error that is costly and hard to notice | `opus`, effort `medium` or `high` | The only case that repays the price |
| `fable` | never by your own choice | Owner request only (`SKILL.md` §"Model selection") |

4. **Count.** One thread per independent question, 3 by default and 5 at most unless the owner asks for more. Put a
   tool-call limit in every research brief.

After a failed check: raise the effort when the worker skipped work, raise the model when it misunderstood the work.

A skill that tells you to spawn `general-purpose` without a model does not lift this rule: add `model` to the call.
By default an unnamed `general-purpose` subagent runs on the session's model. `at init` (repository settings) and
`at update` (user settings) set `"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet"}`, which makes it Sonnet unless a value
was already there; a `model` on the call or in the card still wins. It does not
reach forks or the built-in Explore and Plan agents. When the session runs on Fable, the `spawn-model.sh` hook refuses
those three without a model; a fork always inherits, so use a role card instead.

### Opus on a routine role

`implementer`, `execution-worker`, `reviewer` and `researcher` run on Sonnet. To put one on `opus`, add a line to the
dispatch prompt: `Opus reason: <why>`. Without it the `spawn-model.sh` hook refuses the call. Valid reasons:

- data loss or crash safety: in the model lab Sonnet's one failure there passed its own tests;
- a root cause still unknown after one attempt;
- a check that failed because the worker misunderstood the work: name the check;
- the model policy puts the dispatch on Opus: the final review (`final-reviewer`), a fix round past the cap
  (`escalation`), `offensive-security`, or a role the repository raised in `.agents/model-policy.json`;
- Sonnet's usage limit (`--fallback`);
- the owner asked for it, for example for speed.

Start merges, concurrency fixes, phase reviews, audits and research on Sonnet: it passed them in the lab at half the
cost. "Important", "complex" or "large" is not a reason. Do not switch to `general-purpose` to avoid the line.
The evidence is in `docs/resources/models/model-matrix.md` of the agents-template repository.

### When you run on the frontier model

The owner picked Fable for the thinking, not for the typing. Keep for yourself: the plan, the decisions, the dispatches
and the judgment on what comes back. Send drafting, audits, research, browser checks and mechanical edits to `sonnet`
(or a role card). `opus` needs a reason you can state in the dispatch: on a role card one from the list above, elsewhere
also a design question. Reconciling review notes or running a lab check is not one. Your context is the largest cost:
keep file reading and long command output in the threads, and take back at most 15 lines from each.

## Role per dispatch

| Dispatch | Role to resolve |
|---|---|
| Exploration, search, a status read | `status` (no card: the read-only Explore agent, with the model named) |
| Web research, library or doc comparison | `researcher` (its card cannot write files: it returns the report) |
| Test run, diagnosis, shell work | `execution-worker`, never for a review or an audit |
| Rendered page, served build, live UI check | `browser-checker` (needs the `chrome-devtools` MCP tools: `at addon enable browser`) |
| Implementation | `implementer` (`--variant budget` for a mechanical slice with exact examples, `--variant risky` when an error could lose data) |
| Review of one phase, scoped re-review, audit of code or a document against its spec | `reviewer` (it cannot run commands: give it the diff as a file) |
| A fix round past the cap | `escalation` |
| Final review | `final-reviewer` |
| Security review, plan critique | `security-auditor`, `plan-critic` |

## Cheaper models and effort

When the plan is specific enough (exact file paths, code snippets, acceptance criteria), cheaper models
and lower effort execute reliably.

## Fix rounds

Detail of SKILL.md §"Fix loop".

| Round | Who | Prompt |
|---|---|---|
| 1–2 | the same implementer, resumed where the runtime allows; otherwise a fresh dispatch with the findings file | "Address findings 1..n; do not touch anything else." |
| 3 and later | a fresh implementer on the strongest model class | "A prior implementer attempted this slice twice; you own it now. Findings: …" |

## Review stages

The brief's `Stage: spec | quality | both` line selects what a `reviewer` runs. A small slice runs
both stages in one `Stage: both` reviewer (`SKILL.md` §"Review round").

## Recursive mitigation

Detail of SKILL.md §"Recursive mitigation".

This prevents:

- wasted tokens scanning irrelevant skills
- confused agents that lose focus on their narrow assignment
- context pollution from loading the full operating contract

## Skepticism directive for reviewers

- read the actual diff, not the summary
- check each acceptance criterion against the code
- look for untested edge cases and silent regressions
- do not trust "all tests pass" without checking what the tests actually verify

## Over-cap replies

The `SubagentStop` hook writes `<agent-id>-<n>.md`, never over an existing file, into the first that applies:

1. an armed run: `<run dir>/replies/`;
2. dispatch-first: `.local/threads/` of the checkout of the subagent's cwd, when git ignores the file there and
   that checkout is not a linked worktree (removing a worktree would delete the file);
3. dispatch-first otherwise: `replies/` in the run-guard state directory.

An agent type without the status block is asked for the answer and counts, not a status line.
