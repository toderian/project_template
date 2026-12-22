---
name: ask
description: "Put a decision to the user so it can be answered without scrolling back: context, the question, options with consequences, what each affects, a recommendation, and what happens with no answer; as an interactive choice menu where the harness has one. Use when you are about to ask the user a question or need a decision, when a run parks questions for the owner, or when the user says a question lacks context, asks \"what does this affect\", \"what do you recommend\", or asks you to re-ask."
argument-hint: "Which open question should I re-ask? (default: every question still open in this conversation)"
metadata:
  pack: core
---

# Ask

## Purpose

A question the user cannot answer from the question alone costs a round trip: they ask for context,
you answer, they decide. Write every question so that a reader who has not seen the rest of the
conversation can decide from it.

Invoked by the user with no argument, re-ask **every** question still open in this conversation in
the format below, the ones you asked badly included.

## Process

### 1. Decide whether to ask at all

- A fact you can find (code, tests, docs, a command, the web): find it, do not ask.
- A choice that is cheap to undo and has a conventional answer: take it, say so in one line.
- A decision already made in this conversation, the task file or a `Ruling:` / `Decision:` line: use it.
- Read `at ruling list [--class <class>]` first: it prints the standing rulings in `.agents/rulings.md`. What
  one answers is not asked; a later ruling of a class wins. A ruling is never a permission.
- Inside a run, another repair or review round, dropping a step existing evidence already covers, and
  any choice that keeps the agreed scope are the coordinator's: decide, log a `Decision:` line, go on
  (the classes in `agents-core:unattended-run` step 5).
- In an armed run with unblocked work open, the hook refuses `AskUserQuestion`: park it as `Note: parked: owner-only: <question>` with `Needs you:` above `Run:`, and continue; self-rule (`Ruling:`) only a review cap or a fix-or-defer question. Ask only once nothing unblocked is left. Unblocked means a row that is implementing, reviewing or fixing, or pending with no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask.
- What is left is the user's: a trade-off between things they own (scope, risk, money, time, other
  people), an action that is hard to undo, or an authorisation outside the run's grant.

Done when every remaining question passes the last test.

### 2. Batch

Ask every question you can ask now in one message, numbered. A question whose answer depends on
another open question waits for the next round. Order by what unblocks the most work.

### 3. Write each question

```markdown
### Q1: <the decision, ≤ 10 words>

**Context:** <what you were doing, what you found, why the repo cannot decide it. 2–4 sentences.
Full names for files, tasks, hosts and jobs; nothing that needs earlier chat to resolve.>

**Findings:** <what you found that led to the question; at most two lines>

**Question:** <one sentence ending in a question mark>

**Options:**
- **A: <label> (recommended)** — <what happens next; what it costs>
- **B: <label>** — <what happens next; what it costs>

**Affects:** <files, behaviour, tasks, other people; reversible or not>

**Recommendation:** A, because <one clause>. Cost if wrong: <one clause>.

**If you don't answer:** <what I do meanwhile, and what waits>
```

- Two to four options, mutually exclusive, the recommended one first. "Do nothing" is an option
  when it is a real choice.
- An option states its consequence, not its mechanism: "the scan restarts from zero, about 20
  minutes", not "pass `--force`".
- No recommendation is allowed only when you can say what you would need to know to have one.
- One decision per question. Split "A, and should I also B?".

### 4. Deliver

- **The harness has a structured question tool** (an interactive menu): use it. One menu question per
  decision, up to the tool's limit per call, further questions in a second call. The user may see
  only the dialog, so the question text itself carries the Context, the Findings and the question, each option's
  description carries its consequence, and the recommended option is first and labelled. Put
  `Affects` and `If you don't answer` into the question text when they change the choice.
- **No such tool:** the Markdown block above, then one line that says how to answer
  (`Reply e.g. "1A 2B"`).
- **A run keeps working while it waits:** ask once. Until the answer, every progress or status message
  carries `Needs you: <the question, one line>` above its `Run:` line; a status reply starts with it.
  An unanswered question is re-surfaced that way, never asked again.
- **A supervised run** (`AGENTS_SUPERVISOR` set): the question goes through `at sup ask`, with its
  options and `--recommend`, never as a chat or parent-session message.
- **A permission classifier denied an action the owner already authorised:** say the harness refused
  it, not the owner, give the exact `! <command>` line for the owner to run, and ask once.

After the answers: restate each decision in one line, record it where the work keeps decisions (the
task file, or a `Decision:` line in the run state), and continue.

When an answer sets a standing preference ("always", "from now on", the same question answered before),
record it: `at ruling add --class <class> --quote "<the owner's words>" [--task <ID>] <text>`, and commit
`.agents/rulings.md` with the work. It appends `- <date> [<class>] <text> (from: <task|chat>) — owner: "<quote>"`.
Classes: `fix-or-defer`, `review-cap`, `implementer`, `branch`, `lab`, `preview`, `speed`, `run-order`, `push`, or
another `[a-z0-9-]+` slug. A ruling whose class or text names release, deploy, data loss, credentials or merge
is refused: those are asked each time.

## Quality bar

- Each question can be answered by someone who reads only that question.
- Every option names what happens and what it costs; exactly one is recommended.
- Nothing asked that a lookup, a convention or an earlier answer already settles.
