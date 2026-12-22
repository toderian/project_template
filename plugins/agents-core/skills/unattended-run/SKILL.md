---
name: unattended-run
description: "Check that a task, plan or chain of tasks can run from start to end with nobody answering, mark it `Execution: unattended`, record what the agent is authorised to decide, and apply the decision rule while it runs: decide inside the authorised scope and log it, park the rest, keep going. Use when the user wants a task to run overnight, end to end, without stopping or without questions, asks \"can this run autonomously\" or \"will you need anything from me\", or when a task being executed carries `Execution: unattended`."
argument-hint: "Which task, plan or chain should run unattended?"
metadata:
  pack: core
---

# Unattended Run

## Purpose

A run that stops at 23:00 to ask something costs the night. Find every such stop before the run
starts, get the answers once, write them where a later session reads them, and during the run decide
what the owner authorised instead of asking. Every decision taken that way is recorded, so the owner
can audit the run afterwards.

This skill is the check before the run and the decision rule during it. It does not execute
anything: the run itself goes through the skill step 5 hands off to.

## Process

### 1. Resolve what runs

The task or plan file; for a parent task, every open child in the order the parent gives. Read each
file in full. Done when you can list the tasks and their phases in run order.

### 2. Readiness check

Check each line yourself, with a command where one exists. A line you cannot check is a gap.

| Check | Passes when |
|---|---|
| Plan | every phase has a checklist, acceptance criteria and checks with exact commands; no `TBD`, open question or undecided option anywhere in the chain |
| Dependencies | every `Blocked by` is inside the chain and ordered before its dependant, or already done |
| Decision points | you searched the files for every place that says ask, confirm, approve, decide or "owner", every `Work mode: ask`, every `blocked` / `parked` row of an existing run state; each one is answered now or answered in step 3 |
| Access | a harmless probe of every external system the checks use succeeds now: remote hosts, APIs, containers, lab locks, credentials, free disk and memory |
| Permissions | the commands the plan needs run without a permission prompt in this session, and none of them is one the safety hooks block |
| Autonomy | the effective autonomy level covers every action in the plan; each action above it is listed as owner-only |
| Shared resources | no other session or job holds what the run needs (a lab, a checkout, a port), or the plan says how to wait for it |
| Duration | every long step has a timeout and runs in the background with a named way to notice it finished or died |
| Recovery | the run state is committed per phase, so a session that dies resumes from disk |
| Notification | `git config agents.notifyCommand` or `AGENTS_NOTIFY_CMD` is set, `at notify "unattended run: test" </dev/null` ran, and the owner confirms the message arrived. Without it a blocked run waits unseen: record that as a named gap |

Done when every line has a result: pass, or a named gap.

### 3. Ask everything now

The owner answers once, before the run, and not again until it ends. So collect every decision the
run will need, not only the gaps from step 2. Walk each phase as if you were executing it and write
down each point where you would have to choose or be allowed:

- **About the task:** an ambiguous requirement, two valid designs, a scope edge ("does this include
  X?"), a threshold or name the plan leaves open, what counts as done when a criterion can be read
  two ways, what to do when a likely failure happens (a check that is already red, a missing
  fixture, a host that is down, a review that does not converge).
- **About authorisation:** every system the run touches and what it may do there: restart, reconfigure,
  delete and recreate, switch modes, hold a lock, spend money or quota; which branches it may commit
  to; what it may do to another session's work; what always waits for the owner.

- **Asked every time, each through `agents-core:ask` with its recommended default:**
  1. Lane cap for the night, for a plan with independent phases (`at task run --lanes N`). Recommend 2.
  2. The model refuses, or a safety classifier stops a step. Recommend running that one phase on the
     other harness (`at task run <TASK-ID> --phase N --harness codex --retry-blocked`), else park it.
  3. Another session holds a shared resource (a lab, a port). Recommend waiting up to N minutes (name N),
     then stopping only a process the run itself started (an orphan of an earlier worker of the same
     pack), else park.

  For a fenced, reviewed run (phases with `Files:` and a review per phase, as in a supervised pack), also:

  4. **Fence overrun:** a phase needs a file outside its `Files:`. Recommend: allowed for named
     neighbours (the same module, its tests) when the reviewer signs off, recorded in the run notes;
     park when it reaches another task's fence or another repo.
  5. **A review rejects a default:** a critical or important finding contradicts a `Defaults:` line.
     Recommend: take the reviewers' version when it is stricter than the default and inside the fence,
     and log a `Decision:`; park when it widens scope or is looser.
  6. **A found defect or an unrelated red check at the end:** recommend capturing it as an inbox idea
     with the evidence, and closing the task when its own criteria pass and the red check is the same
     on the base branch; park when the task caused it. A review finding tagged `(adjacent)` or
     `(pre-existing)` is never this question: it is a follow-up, filed at closeout.

  Each answer is one `Defaults:` line; `at sup ready --pack` warns when one of 3-6 has none.

Then make sure you would build what the owner expects, not only what the text allows:

1. **Play it back.** Per phase, tell the owner in two or three sentences what you will build and what
   they will see when it is done: the files or screens that change, the behaviour before and after,
   what you will leave alone. A wrong picture shows here, while it costs one sentence to correct.
2. **Grill the task** with `agents-core:grilling`: treat the plan as the design tree and question
   every branch the playback or your walk left open, each question with your recommended answer,
   until the owner confirms the shared understanding. Authorisation questions go in the same rounds.

Look up what you can; only the owner's choices are asked. Stop when a full walk of the plan produces
no new question and the owner has confirmed the playback.

Verdict: `READY` when step 2 has no gap, this step has no open question and the playback is
confirmed; otherwise `NOT READY`, and the run does not start. Re-run the failed lines of step 2 after the answers.
The `READY` verdict names the autonomy level the run will use (`at grant show <TASK-ID>`, or `at sup level --task
<TASK-ID>` under a supervisor): an owner-started run (armed by `agents-core:execute-plan`, or in an open pack)
reads `decide` unless the owner set another. The owner sets one by typing a whole message such as
`decide for <TASK-ID>` or `autonomy strict <TASK-ID>`; you never record a level yourself.

### 4. Record the mark and the scope

Authorisation is the owner's words, never your inference: draft the section from their answers, show
it, and write it only after they confirm.

1. Set the metadata row `Execution` to include `unattended` (comma-separated with other values). In
   a plan file without metadata rows, a line `Execution: unattended` under the title.
2. Add to the task file (the parent, for a chain; children inherit it):

   ```markdown
   ### Unattended run

   Checked: <date>, READY
   Authorised: <what the agent may do without asking: hosts and services it may restart or
   reconfigure, data it may delete and recreate, modes it may switch, spend>
   Owner only: <what always waits; default: code-repo merge (unless granted), release, deploy, anything that loses data or evidence>
   Defaults: <one line per pre-answered decision: "if X, do Y">
   Watch: <on | off>
   Watch budget: <total USD for all restarts>, at most <N> restarts
   At review cap: <continue, unless a Defaults override says park>
   Lanes: <N, the lane cap for the night>
   On refusal: <what to do when the model refuses or a safety classifier stops a step>
   On shared resource: <wait up to N minutes, then park | other>
   ```

   `Owner only:` never lists hub PRs: the run merges those. "code-repo merge" there means the agent
   does not merge that PR; it is never a stop: the PR waits as `Merge pending:` and the work stacks
   on its branch. The owner confirms this line with the section. In an unsupervised run the run guard lets a
   turn end only on `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`, with a default class (step 5), or
   in place of `<class>: <item>` an item of this line or a tool item. Grants the owner types in
   chat live in the grant store only; do not copy them into the task file.

   Whoever starts `at task run` passes `At review cap:` as `--at-review-cap park|continue` (`continue` when
   the line is missing) and
   `Lanes:` as `--lanes N`; the driver reads neither from the file. In a run inside a session these
   four lines count as `Defaults` lines in step 5, so `At review cap: park` parks the phase.

   Restarting a dead session is an authorisation, given per task: ask for it in step 3. `Watch: on`
   lets a watchdog outside the session restart it headless, within that budget, if its process dies;
   `Watch: off` when the owner declines. Add a line `allow bypass` only when the owner grants, in
   words, restarts in `bypassPermissions` mode for a run that already uses it.

   Answers about the task itself go where the task keeps them: the phase checklist, the acceptance
   criteria or the design section they change. `Defaults` holds the rest, one line per answer from
   step 3, so no answer lives only in chat. A corrected playback is a plan change: edit the phase
   it corrects. A required check may be left out only when the owner says so: write it as the line
   `Defaults: Check not run: <name>` (`any` for every check); without it `at sup land` refuses a task
   whose closeout records `Check not run: <name>`.

Done when the section is in the file, confirmed, and committed with the task. If the owner asked
only for the check, stop here and tell them the task is ready to start. If they asked for the run,
go on to step 5 in the same turn.

### 5. Start the run, and decide during it

**Hand off first.** Load `agents-core:execute-plan` (unless this session already runs under it) on
the same task, plan or chain and do every phase through it: right after step 4, and whenever you
pick up a task that already carries the mark. The one exception is a phase the owner or an
`On refusal` line sends to `at task run`. Do not implement a phase, dispatch a reviewer or write a
run state before it is loaded. A run started without it has no valid run state and no run guard,
and its first turn that ends on a progress summary stops the night. Done when `at run-guard status`
lists every task of the run (or the plan's `state.md`). Exit 3 means this harness has no guard:
hold the `Run:` rule by hand.

**Default decisions.** They hold in every owner-started run, with or without a grant; none is a question.

| Point of choice | Do |
|---|---|
| A finding inside the task's scope | Fix it here. A follow-up is for work outside the scope |
| Blocking findings at the review cap | Under `at task run`, another round runs while the blocking count reached a new minimum within the last two, up to the repair ceiling; a run you coordinate yourself adjudicates at the cap. At a cap or ceiling the run records a `Ruling:`, files follow-ups and continues; it parks an item only when it is owner-only. Stamp a spent push gate with `at peer cap`. Owner-only here: a `[C]` inside an acceptance criterion, an unmet criterion or failed required check. A `[C]` whose acceptance loses data or evidence, inside an acceptance criterion or not, is the owner's. |
| Which implementer, which branch | The repository's convention |
| A lab resource or preview declared in `.agents/resources.json` | Hold it with `at lease take <name> --for <TASK-ID>` (add `--ttl <minutes>` for an entry with no `kind`; a worker adds `--serve` to start a declared `serve`); for a `service` or `host` entry that also takes it over from an archived or finished task |
| Options with a recommendation | Take the recommendation, except for an owner-only item; log a `Decision:` line with the cost if wrong |

Owner-only by default, the classes the run guard accepts from an unsupervised run as `owner-only: <class>: <what> | reply: <answer>`
(a supervised worker: see the end of this skill): `scope` (changing what is built), `acceptance`
(changing or waiving a criterion or required check), `security`, `money` (spend or quota outside the grants),
`legal` (legal or policy), `data-loss` (anything destructive or losing data or evidence), `release`, `deploy`
(a deploy or a shared environment not declared as above), `credentials` (real credentials or targets),
`external` (effects outside the repository and the run). The task's `Owner only:` items add to them.

**Decision classes.** Every coordinator decides in the interest of finishing the task: a supervised
worker, the supervisor's tick, and a direct coordinator running `agents-core:execute-plan` with no
supervisor, whether or not the task carries the mark.

- **Decide, never ask:** the "Default decisions" above, a repair round under the ceiling included; dropping a step whose criterion existing evidence already covers (never a
  `Required` step, a security or data-migration check, or a criterion whose only evidence is that
  step); a choice between options that keep the agreed scope and acceptance; retries, order, lanes,
  and the model or harness of a phase; a follow-up task for an out-of-scope finding; anything
  reversible inside the task's checkout and branch.
- **Owner only:** the default classes above, every item of the task's `Owner only:` line, a sign-off the task
  reserves, and a push or merge the owner's git rules ask about or deny (`agents-core:git-discipline`). A push
  the rules allow is never a question.

The rule below applies from the first phase to closeout. At each point where you would ask the owner:

1. **A `Defaults` line answers it:** do that.
2. **Inside `Authorised` or the decide class:** take the option you would recommend, act, and add to
   the run state:

   ```text
   Decision: <the question> — <what you chose> — why: <one clause> — cost if wrong: <one clause>
   ```

3. **Owner only, irreversible, or it loses data or evidence:** do not act. Set the row to `parked`,
   add `Note: parked: owner-only: <the question, with the option you recommend>` (phase form
   `Note: parked phase N: owner-only: …`), and continue with the next phase or task that does not
   depend on it. A `PARKED:` push is such a row, and a merge waiting on the owner is `Merge pending:`: neither is a stop. A question in neither class is decided when it is reversible inside the task,
   parked otherwise. An item parked only until you decide it later (a decide-class item waiting on
   evidence) is `Note: parked: decide: <question>`: the run guard does not let the run stop on it.

**Asking.** Ask the owner only an owner-only item, and ask it once. While unblocked guarded work is open, the PreToolUse hook refuses `AskUserQuestion` in any armed run: park the question (`Note: parked: owner-only: …`, `Needs you:` above `Run:`) and continue; self-rule (`Ruling:`) only a review cap or a fix-or-defer question; baseline acceptance, merges and evidence loss stay the owner's and parked. Ask only once nothing unblocked is left. Unblocked means a row that is implementing, reviewing or fixing, or pending with no `After:` on a parked or blocked row; all rows committed, no run state or an unreadable one lets you ask. Batch every open owner question
into one ask per wake. An unanswered question is re-surfaced in `Needs you:` on every status, never
asked again. Under a supervisor, the question goes through `at sup ask` (below), never as a chat or
parent-session message; an identical open question is not queued twice.

A failing tool or host is not a decision point: retry twice with a changed approach, try the
alternative the plan allows, then park.

**Under a supervisor** (`AGENTS_SUPERVISOR` is set): a decision outside `Authorised` and the decide class goes to
`at sup ask "<question>" --option … --recommend …` (`--source` is no place for evidence paths: put them in the
question), and a shared resource to `at sup need <resource> --minutes <n>` (`--minutes` is required; `at sup release
<resource>` when done; `at sup need --cancel <resource>` withdraws a need you no longer have). A lab for a step
with a `Needed-if:` line adds `--reason 'Needed-if holds: <evidence>'`: the supervisor grants it only then
(`agents-core:execute-plan` references/revalidate.md). Both print the exact
`WAITING supervisor: <id>` line: end the turn with it as the last line. On waking, read `at sup inbox`,
then `at sup inbox --ack <id>` for each entry you used. Keep working on what does not depend on the answer.
Before a `need`, read the phase's `Resources:` line and ask within it, or say in `--reason` why you need
more. An `at sup ask --no-block` never ends the turn: keep working, and when only its answer is left to
wait for, end the turn with `WAITING supervisor: <Q-id>`. Never wait in a shell loop that polls the
inbox: the session then looks busy and nothing wakes it. A required check is never dropped because its
lease is busy: wait for the grant. Only the owner, or an `Authorised:` line, may waive it.
An owner-started task reads `decide` unless the owner set a level. The stop line depends on who runs:

- **Unsupervised armed run:** `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`.
- **Supervised worker at `decide`** (`at sup level` prints it): `Run: BLOCKED owner-only: <item>[: details]`,
  where `<item>` is a whole item of the task's `Owner only:` line, with no class prefix. Without that line the
  items are those of the default line, the class names. A tool owner act and `data-loss: <path or command>` pass
  too.
- **Supervised worker at `full`:** only a tool owner act or `data-loss: <path or command>`.

A supervised worker needs no `| reply:`. A code-repo merge is never a stop, in any run. `new gate` is refused at
`decide` and `full`, and `review cap` needs the `Note: review cap reached:` line. Ask everything else with
`at sup ask`: the supervisor decides it at that level.

Without a supervisor, a shared resource is taken with `at lease run` and a batch of long jobs gets a
`Schedule:` line (`agents-core:execute-plan` step 5.9).

Never end a turn on a status summary. The turn ends only when everything is committed or parked, or
on the `Run:` line the run guard accepts.

### 6. Report

When nothing can proceed, before closeout, run `at task report <TASK-ID>...` for every tracked task
of the run (an id like `ABC-12`). It writes `docs/tasks_manager/_reports/<date>-<TASK-ID>.md` from the
run state, the task file and the recorded commits: each phase, every `Decision:`, `Ruling:` and
`Note: parked` line (both `Note: parked: <question>` and the driver's `Note: parked phase N: ...`),
and what is open now first under "needs you". Commit the report with the run; a rerun gives the
same file. Do not compose the summary by hand. A plan-only run has no task id: list the same lines
by hand from its `state.md`.

Put the parked questions from the report to the owner through `agents-core:ask`, all at once, in
one message; one already asked is re-surfaced in it, never asked as a new question. The
`Decision:`, `Ruling:` and `Note: parked` lines are copied into each task's completion summary at
closeout.

## Quality bar

- Every stop the plan could cause was found before the run, not during it: a decision point met
  during the run that step 3 could have foreseen is a defect of the check.
- Every answer the owner gave is written in the task file.
- A run inside a session went through the hand-off in step 5: the run guard was armed before the
  first phase started.
- The scope section is the owner's confirmed words and is committed.
- Each decision taken without the owner has a `Decision:` line; each one not taken has a `parked` row.
- A parked row stops only what depends on it.
