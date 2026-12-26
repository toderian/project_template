# Which model for which subagent

Evidence behind the spawn rules, collected on 2026-12-25. The rules themselves live in
`plugins/agents-core/skills/subagent-protocol/references/dispatch-details.md` §"Before you spawn" and, in short form,
in `plugins/agents-core/seed/user-rules.md`. The roles' models are in `plugins/agents-core/model-policy.json`.

## Decision

| Work | Model |
|---|---|
| Read-only or mechanical, cheap to check: search, inventory, extraction, a review of a short file | Haiku |
| Web research, synthesis, a normal change | Sonnet |
| Ambiguous judgment, architecture, a root cause unknown after one attempt, an error that is costly and hard to notice | Opus |
| Only when the owner asks | Fable |

## Why the choice must be explicit

Claude Code picks a subagent's model in this order: the `model` of the call, the agent card's `model`,
`CLAUDE_CODE_SUBAGENT_MODEL`, the parent's model. A `general-purpose` agent spawned without a model therefore costs what
the session costs. Some research skills spawn exactly that. In one machine's history every subagent that ran on Fable
had inherited it; none was chosen.

## Small comparison

Haiku 5.5, Sonnet 5.6 and Opus 5.6, effort `medium`, two runs per cell, graded against known answers. Cost is the
average per run.

| Task | Haiku | Sonnet | Opus |
|---|---|---|---|
| Extract 8 facts from a long page | 8/8, $0.01 | 8/8, $0.20 | 8/8, $0.40 |
| Answer 8 questions about this repository's code | 8/8, $0.01 | 8/8, $0.22 | 8/8, $0.40 |
| Find 8 planted bugs in a short file | 8/8, $0.002 | 8/8, $0.03 | 8/8, $0.05 |
| 6 history questions, web research | 5/6, $0.08 | 6/6, $0.23 | 6/6, $0.30 |

Both Haiku runs missed the same web question, and one of them "corrected" a premise that was right. Sonnet and Opus gave
the right figure and said that no page they had opened confirmed it.

Limits: few runs, and the first three tasks were too easy to separate the models. Long coding, architecture and hard
debugging were not tested, so this says nothing against Opus there.

## Routine roles stay on Sonnet

In the 20 hours after 1.40.0, 89 implementer and execution-worker runs were started with `model: opus`, although their
cards say Sonnet; they cost $313 at list price. A lab on 2026-12-26 compared both models on those task types: Sonnet
passed as often as Opus on 8 of 9, at about half the cost
(`docs/resources/models/model-matrix.md` §"Lab results 2026-12-26"). Opus on these roles therefore needs a reason line,
which the `spawn-model.sh` hook checks. If fix rounds rise after this change, move that task type back to Opus.

## Published evidence

Read through a summarising fetch tool: check a figure at its source before you quote it.

- Anthropic suggests Haiku for subagent tasks, Sonnet for well-scoped work, Opus for complex agentic work, and Fable only
  when Opus at its highest effort still falls short.
  <https://platform.claude.com/docs/en/about-claude/models/choosing-a-model>
- Terminal-Bench 4.0: Haiku 5.5 39.2%, Sonnet 5.5 70.6%. Do not give Haiku open-ended coding.
  <https://www.anthropic.com/news/claude-haiku-5-5>
- At low effort Haiku may skip searches or checks.
  <https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5>
- One blogger's single run: eight parallel Haiku researchers cost 51% more than one Sonnet and were no faster.
  <https://www.aiviolabs.com/en/blog/haiku-5-5-as-a-subagent>

## When to look again

After a new model generation or a price change, or when a cheaper model's work keeps failing its check.
