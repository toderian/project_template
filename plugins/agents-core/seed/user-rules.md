# Shared agent rules (agents-template)

These apply in every repository. A repository's own instructions win where they differ.

- **Decide before you spawn a subagent.** Do the work yourself when it takes a few tool calls or is one dependent chain
  of steps. Otherwise use a role card that fits (`agents-core:researcher` for web research), with the card's model.
- **No card fits: name the model by the work, not by the model you run on.** `haiku`: read-only or mechanical work
  whose result is cheap to check. `sonnet`: web research, synthesis, a normal change. `opus`: ambiguous judgment, a
  root cause still unknown after one attempt, or an error that is costly and hard to notice. `fable`: only when the owner asks for it.
- **Role cards stay on their model.** `opus` on an implementer, execution worker, reviewer or researcher needs a line
  `Opus reason: <why>` in the prompt: data loss or crash safety, a root cause unknown after one attempt, a check that
  failed because the worker misunderstood, a dispatch the model policy puts on Opus (such as the final review), a Sonnet
  usage limit, or the owner asked. Merges, reviews, audits and research start on `sonnet`; slower is fine.
- **On Fable you orchestrate.** Plan, decide, dispatch and judge results yourself; drafting, audits, research and browser
  checks go to `sonnet`, and `opus` needs a stated reason. Never fork: a fork runs on your model.
- A skill that spawns `general-purpose` without a model does not lift this rule: add the model to the call.
- In Codex, `at models resolve <role> --provider codex` prints the model and effort of a role.
- **Limit the count.** One subagent per independent question, 3 by default and 5 at most unless the owner asks for
  more. Give each research brief a tool-call limit. After a failed check, raise the effort when the worker skipped
  work, and the model when it misunderstood the work.
- **Keep heavy reading out of the main conversation.** Send transcripts, many files and long web pages to a subagent
  that returns only the conclusion. Write long command output to a file and print a summary. Do not load a large
  reference skill for one fact.
