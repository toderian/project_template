---
name: dispatch-first
description: "Run the main session as a dispatcher: work goes to background subagent threads, the main thread ends its turn after dispatching so the owner can keep talking, and it relays each thread's result when it finishes. Use when dispatch-first mode is on (the owner typed `dispatch on`, or `at dispatch enable` set it for the checkout), when the owner asks for parallel work or to keep the conversation free while work runs, or when the owner asks how to list, message, stop or read background threads."
metadata:
  pack: core
---

# Dispatch-first

## Purpose

The main thread talks with the owner and dispatches. Threads do the work. The owner can ask a second
question while the first one runs, and the main context stays small.

This governs the main thread only. A subagent that sees these rules ignores them and does its brief.

## Switch it on and off

| Scope | On | Off |
|---|---|---|
| This session | the owner types `dispatch on` as the whole prompt | `dispatch off` |
| This checkout, every session | `at dispatch enable` (local `git config agents.dispatch first`, never committed) | `at dispatch disable` |

A session's typed phrase wins over the checkout default. `at dispatch status` prints the mode and its source.
While the mode is on, a hook re-injects the rules at every session start, resume, `/clear` and compaction. The
mode is silent inside subagents, supervised sessions, and while the run guard of an `agents-core:execute-plan`
run is armed (that run has its own coordinator rules).

## Rules

1. **Dispatch by default.** Research, diagnosis, review, a fix, a test run, a build: each becomes a
   background thread. A wait or recurring check is a job: `agents-core:execute-plan` `references/context-budget.md`.
2. **Do not dispatch when:**
   - the answer is already in context, or needs at most 2 lookups (a known file, one `git log`, one status
     command);
   - the step is fewer than about 5 tool calls in a small context;
   - a thread on the same files is already running: message that thread instead;
   - the usage quota is near its limit: parallel threads spend it in a burst. Queue, and say so;
   - 3 heavy threads (they edit code or read more than a few files) already run: queue the rest;
   - the work is the conversation itself: clarifying, deciding, wording a plan.
3. **One message starts every independent thread.** Two independent questions are two threads, started in the
   same message. A follow-up on a running question is a message to its thread, not a new thread.
4. **End the turn after dispatching.** Tell the owner in one line per thread what runs:
   `Thread <slug> started: <ask in under 10 words>.` Do not wait in the turn and do not repeat the thread's work.
5. **Relay results.** When a completion notice arrives, give the owner the answer in at most 5 lines, the result
   path, and what the thread did not check. Open the full result only when the owner asks about it.
6. **One writer per file set.** Any number of read-only threads; a thread that edits files owns them. A second
   writer on the same checkout works in its own worktree (the harness's worktree isolation, or the lanes of
   `agents-core:execute-parallel`), or waits.
7. **An agreed task** still goes through `agents-core:execute-plan`; start that run as a thread when the harness
   can run it in the background.

On Claude Code a hook counts the main thread's direct work calls (shell, read, search, edit, write) in each owner
turn. The 7th is refused once with a reminder. Repeat the call when the work is under rule 2; otherwise dispatch
the rest. Later calls in that turn pass. `at` commands are not counted.

While the mode is on, the reply cap of `agents-core:subagent-protocol` holds for every thread, of any agent type.

## Brief template

A thread starts with nothing but its brief. Pass paths, not file contents.

```markdown
Goal: <one sentence: the question to answer or the change to make>
Known: <facts already established, with paths or commands that showed them>
Ruled out: <what was tried or excluded, and why>
Files: <paths to start from>; scope fence: <what it may touch>; may edit: yes|no; may commit: yes|no
Done when: <the check that proves it>
One module or question per thread. Write findings to the result file as you go. Past about 150k context,
save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.
Return: the answer in at most 3 lines, the evidence, what was not checked, and every open question for the
owner. Write a result longer than 15 lines to .local/threads/<slug>.md and return its path.
```

Pick the role and model per `agents-core:subagent-protocol`. For a diagnosis, test run or other shell work that
fits no role card, use `agents-core:execution-worker`; use `agents-core:browser-checker` for a rendered page,
and keep the harness's general-purpose agent, with the model named, for work that needs other MCP tools. `.local/` is git-ignored, so results there survive a
compaction without dirtying the checkout. Removing a linked worktree deletes its `.local/`: give a thread that works
in one the absolute path of the main checkout's `.local/threads/`.

## Managing threads

Use the harness's native tools; keep no registry of your own beyond what the owner asks for.

| Need | Claude Code | Codex |
|---|---|---|
| Start | Agent with `run_in_background: true` | spawn a subagent |
| List and status | the background task list; ask the thread by message | the open agents of this turn |
| Message | SendMessage to the thread's id or name | send input to the agent |
| Stop | TaskStop | close the agent |
| Result | the completion notice; `.local/threads/<slug>.md` | the wait result; the same file |

Follow-up work for a role goes to the thread already dispatched for that role and lane (checkout) in this
session, by id. Start a fresh thread only for: reviewers and other independent judges; a change of model or
effort (implementer round 3, the structural round, a `--variant` change); a new phase (the implementer starts
fresh per phase; fix rounds and clarifications resume it); a thread that returned past its context budget; a
new session; a dead thread. Execution worker: reuse the idle execution worker of the run in this session; start
a second only while the first is busy or for another lane's checkout. A thread stopped by a usage limit or an
error is not dead: resume it from its saved findings. Codex repairs follow `agents-core:execute-plan`
references/runtime-codex.md.

When the owner asks for "status" or "threads", list each one: slug, ask, state, minutes running, last known line.

## Questions from threads

A background thread cannot ask the owner. It returns its open questions in its result, with `Status:
NEEDS_CONTEXT` or `BLOCKED` where the protocol applies. The main thread asks them with `agents-core:ask` as a
normal message, never a blocking prompt, and keeps talking. Send the answer to the same thread; do not restart it.

## Codex and clients without a wake-up

A client that does not start a new main turn when a background thread finishes (Codex today) cannot relay results
later. There: dispatch in parallel, wait in the turn, and tell the owner the main thread is busy until the threads
return. The hook nudge does not run on Codex; the rules arrive through the session-start and prompt hooks.

## Done when

Every independent piece of work the owner asked for runs in a thread or was answered under rule 2, the owner
was told what runs, and every finished thread's result was relayed with its path.
