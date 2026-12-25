# Run to the end: waiting, decisions and status

Detail behind SKILL.md §"Run to the end", which holds the rules on how a turn ends and what needs the owner.

## Waiting for workers

Waits and status reads: [context-budget.md](context-budget.md) §"Waiting and status reads". Match results to their
gates, have the execution worker checkpoint the evidence, and collect every terminal result before final closeout.
If the owner defers one item, park it and its dependants and continue independent work.

## Stops, decisions and status

- The description of a `WAITING` names what runs, what starts next and an ETA (`phase 3 review; then commit;
  ~6 min`), so the owner never has to ask for status.
- For the `AskUserQuestion` refusal, unblocked means a row that is implementing, reviewing or fixing, or pending with
  no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask.
- Answer a status question with a progress update in the open turn: per accepted task its latest verified
  result, active worker or next action, and concrete blocker if any. Resume dispatch or waiting immediately.
  `at task status` reads checkpoints without a model turn.
