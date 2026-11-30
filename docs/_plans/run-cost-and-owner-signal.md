# Plan: cheaper long runs and a visible owner signal (1.19.5)

Status: approved 2026-11-30, with decisions D1-D4 as recommended; revised after the architecture
review (plan-critic and Codex both REVISE). Executing; the run state is in
`docs/_plans/_runs/run-cost-and-owner-signal/`.

Source: the analysis of a five-day tracked run in a downstream repo. The evidence names that project,
so it stays in `.local/`. The run's totals:

- 48 compactions;
- about 600 main-thread turns;
- 250 subagents;
- 70 peer runs;
- 1.3 B cache-read tokens.

Two causes are already fixed: detached peer runs (1.19.3), and blockers reported without a fresh
check (1.19.4).

## Goal

A long tracked run in one session:

- hands off before its context passes the budget;
- never copies a subagent's report through its own context;
- notifies the owner when a question is open, even while jobs run;
- answers "what is the status" without a model turn;
- runs independent long jobs together, with a wall-time estimate up front.

## Done when

- Every phase's checks are green.
- `bash scripts/tests/run-all.sh` passes.
- Every new hook path has a test showing it fails open.
- 1.19.5 is released.

## Constraints

- No new runtime dependencies. Only bash, stdlib `python3` and `jq`.
- **Hooks never trap a session.** Each of these lets the action through:
  - a missing transcript;
  - an unreadable file;
  - a missing `jq`;
  - a transcript in a format the hook does not know.
- **Hooks stay fast.** A transcript is read from its tail, never whole: one log was 83 MB.
- **A supervised session is left alone.** When `AGENTS_SUPERVISOR` is set, the new context guard,
  the new HANDOFF branch and the new owner notifications are all skipped, because the supervisor
  already does each of them.
- **Codex runs some of these hooks.** `hooks.codex.json` has `PreToolUse`, `PostToolUse`, `Stop` and
  `SubagentStop`. Codex has no status line, and its transcript is a rollout file that the context
  reader does not parse, so the context guard fails open there. The report check also fails open
  after one send-back.
- **The seed's `statusline.sh` is downstream-owned.** `at init` never overwrites it, so the CHANGELOG
  says how to add the new line by hand.
- No downstream names in anything committed.

## Phases

The phases run in this order: 1, 2, 3, 4, 5, 6, 7.

### Phase 1: owner question notified while jobs run (finding 3)

**Problem.** An owner question sat as the last line of about ten `Run: WAITING` messages for 15
hours, and nothing notified the owner. Ending on `BLOCKED` while jobs run would be the wrong fix:

- `run_watch` stops restarting a dead session that ended on `BLOCKED`;
- the stop's hashed text would change with every change in the job list, so the dedupe would fail.

So the stop kind stays `WAITING`, and the question gets its own line.

Files:

- `plugins/agents-core/hooks/run-guard.sh`
- `plugins/agents-core/skills/execute-plan/SKILL.md`
- `plugins/agents-core/skills/execute-plan/references/run-state.md`
- `plugins/agents-core/skills/ask/SKILL.md`
- `plugins/agents-core/lib/at.py` (doctor)
- `plugins/agents-core/hooks/tests/test-hooks.sh`
- `scripts/tests/test-at.sh`

Shape: `run-guard.sh` grows by at most 15 lines, `at.py` by at most 15, and the skills by at most 12
lines in total.

Steps:

1. **`Needs you:` line.** A `WAITING` stop may carry one line, `Needs you: <the question, one line>`,
   just above the `Run:` line. At that stop, `run-guard.sh` calls the existing `notify_owner` with
   kind `ASK` and only the question as its text. The key is `cksum "ASK <question>"`, so the owner
   gets each question once, and a new question notifies again. The stop kind and `.status` do not
   change, so `run_watch` behaves as today.
   - When `SUP_HANDLED` is set, no notification is sent; a supervised worker uses `at sup ask`.
2. **Skill rules.** These go in `execute-plan`, `run-state.md` and `ask`:
   - an open question goes through `agents-core:ask` once;
   - every later progress or status message keeps the `Needs you:` line until the question is
     answered;
   - a status reply starts with that line.
3. **Permission denials.** This goes in `ask`. When a permission classifier denies an action the
   owner already authorised:
   - say the harness refused it, not the owner;
   - give the exact `! <command>` line for the owner to run;
   - ask once.
4. **Doctor warning.** `at doctor` warns "owner notifications are off: set `git config
   agents.notifyCommand` or `AGENTS_NOTIFY_CMD`" when the repo has a `_runs/` directory and neither
   is set.

Checks:

- `test-hooks.sh`:
  - a `WAITING` stop with `Needs you: Q` notifies once with key `ask-<cksum>`;
  - the same question again sends nothing;
  - a different question notifies;
  - under `AGENTS_SUPERVISOR`, nothing is sent;
  - `.status` still says `kind=WAITING`.
- `test-at.sh`: the doctor warning appears with no notify command and disappears with one.

### Phase 2: status without a model turn (finding 4)

**Problem.** "What is the status" was asked about 25 times and "parent task id" 4 times. Each answer
was a full turn over 200k+ tokens.

Files:

- `plugins/agents-core/lib/task_report.py` or `at.py`: the new `at task status`, reusing
  `task_run.State`;
- `plugins/agents-core/lib/at.py`: `run-guard status --line`;
- `plugins/agents-core/seed/statusline.sh`
- `plugins/agents-core/skills/execute-plan/SKILL.md`
- README
- `scripts/tests/test-at.sh`
- a status-line test

Shape: at most 90 new lines of Python, at most 12 lines of shell in `statusline.sh`, and no new
module unless `task_report.py` cannot hold it.

Steps:

1. **`at task status [<TASK-ID>...]`.** Its run list is every `state.md` that has a row not yet
   `committed`, found in these places:
   - `docs/tasks_manager/_runs/*/state.md`;
   - `docs/_plans/_runs/*/state.md`;
   - the `state` lines of every run-guard marker whose cwd is this repo.

   Each run's rows are parsed with `task_run.State`. It prints one line per run:
   - the run id;
   - rows committed out of total;
   - the current row and its state;
   - the last `Note:` line, cut to 80 characters;
   - the last stop of any armed session: kind, plus its text cut to 80 characters.

   It makes no model call.
2. **`at run-guard status --line --session <id>`.** Prints `run <ids> · <kind> <text, 60 chars>`, or
   nothing.
3. **Status line.** `statusline.sh` reads `session_id` from its input. It tests inline whether the
   marker file exists in the guard directory, and calls `at` only when it does, so a session with no
   run starts no extra process.
4. **Evidence for `session_id`.** Before writing step 3, confirm that the status-line input carries
   `session_id`: check the Claude Code statusline documentation, or dump one real input to the
   scratchpad. If it does not, drop step 3 and keep steps 1 and 2.
5. **Status reply shape.** In `execute-plan`, a status reply starts with `<parent or run id> ›
   <child> phase N: <row state>`, followed by Phase 1's `Needs you:` line when a question is open.

Checks:

- `test-at.sh`, `at task status`:
  - a fixture with one open and one committed run in `docs/tasks_manager/_runs/` and one under
    `docs/_plans/_runs/` lists the two open runs;
  - the fields match.
- `test-at.sh`, `run-guard status --line`: prints nothing without a marker, and the expected line
  with one.
- Status line, run on fixture input:
  - with no marker it prints no third line and never runs `at`; the test puts a stub `at` on PATH
    that fails if it is called;
  - with a marker it prints the run line.

### Phase 3: context hand-off outside the supervisor (finding 1)

**Problem.** Only the supervisor enforces the ~150k-token budget (`sup_watch._context`). A run with
no supervisor compacted 48 times.

A Stop hook alone is not enough. A model that moves from phase to phase within one turn never stops,
and a stop with rows open is never let through. So the guard is built from three pieces.

Files:

- `plugins/agents-core/lib/sup_digest.py`: the tail reader;
- a new `plugins/agents-core/hooks/context-guard.sh`, with `PreToolUse` and `PostToolUse` Bash
  entries in `hooks.json` (the generated `hooks.codex.json` comes from `build.py`);
- `plugins/agents-core/hooks/run-guard.sh`: the HANDOFF branch;
- `plugins/agents-core/lib/run_watch.py`: HANDOFF is never resumed;
- `plugins/agents-core/lib/at.py`: `run-guard context`;
- `plugins/agents-core/skills/execute-plan/SKILL.md` and `references/run-state.md`;
- `plugins/agents-core/hooks/tests/test-hooks.sh` and a unit test.

Shape:

- `context-guard.sh`: at most 70 lines;
- the HANDOFF branch in `run-guard.sh`: at most 20 lines;
- `run_watch.py`: at most 8 lines;
- the tail reader: at most 40 lines.

Steps:

1. **Tail reader.** `sup_digest.last_context(transcript)` reads the transcript backwards in 256 KB
   blocks until it finds the main thread's last `usage` entry, and returns input + cache write +
   cache read. It returns None on:
   - a file it cannot read;
   - a format it does not know, such as a Codex rollout;
   - a file with no usage entry.
2. **`at run-guard context --session <id> --transcript <path>`.** Exit codes:
   - 1 when the session is armed, not supervised, and its context is past the budget;
   - 0 otherwise, including when the context is unknown.

   The budget is `git config agents.contextBudget`: default 150000, and 0 turns the check off.
3. **Note after a commit (PostToolUse Bash).** After a command that ran `git commit`, an armed,
   unsupervised session past the budget:
   - writes `<session>.ctx`;
   - gets this text back as `additionalContext`:

     > context N past the budget: start no new phase; finish this one, write `Note: handoff:` in
     > state.md, commit, end the turn on `Run: HANDOFF`.

   The note repeats after every later commit while `.ctx` exists.
4. **Phase start refused (PreToolUse Bash).** While `.ctx` exists, a command that runs
   `at task brief`, the step that opens a phase, is refused with exit 2 and the same text. This is
   the enforcement: a new phase cannot start, in small or large mode.
5. **HANDOFF at Stop (`run-guard.sh`).** An armed, unsupervised session with `.ctx` that ends on the
   line `Run: HANDOFF`:
   - is let through;
   - gets `kind=HANDOFF` in `.status`;
   - notifies the owner: "context full at N: run `/clear`, then `/agents-core:execute-plan <ids>`".

   Without `.ctx`, a `HANDOFF` stop is sent back as today. The supervisor's `supervisor_handoff`
   branch runs first and is unchanged. Context send-backs never add to `.count`, because none are
   made at Stop.
6. **`run_watch.py`.** A `HANDOFF` status is never resumed with `--resume`, which would bring the
   full context back. The watcher notifies once and exits, as for `BLOCKED`.
7. **Skill text.** The context-budget paragraph in `execute-plan` names the guard and the stop line.
   It drops the "harness's own clear command" wording and the background `at task run` hand-off.

Checks:

- Unit test for `last_context`:
  - a usage entry beyond the first block is found;
  - a sidechain entry is ignored;
  - a file with no usage returns None;
  - a Codex rollout fixture returns None.
- `test-hooks.sh`, using fixture transcripts:
  - under the budget, a commit gets no note;
  - over the budget, the note comes and `.ctx` is written;
  - a later `at task brief` is refused while a non-brief command passes;
  - `HANDOFF` with `.ctx` is let through with `kind=HANDOFF` and a notification;
  - `HANDOFF` without `.ctx` is sent back;
  - under `AGENTS_SUPERVISOR`, there is no note and no refusal, and the supervisor branch is
    unchanged;
  - an unknown transcript fails open.
- `run_watch` test: a `HANDOFF` stop of a dead session gives one notification and no restart.

### Phase 4: reports saved by the hook, never retyped (finding 2)

**Problem.** The orchestrator saved 270 reports by retyping them, about 720k characters, and each
report then sat in its context twice.

**Revised during execution.** The first design gave reviewers the `Write` tool. In Phase 1 the
Claude Code harness refused a subagent's report write ("Subagents should return findings as text"),
so a subagent cannot write its own report. The `SubagentStop` hook can: its input carries
`last_assistant_message`. Decision D2 (the write fence) no longer applies.

Files:

- `plugins/agents-core/hooks/require-subagent-status.sh`: the report save;
- `plugins/agents-core/agents/reviewer.md`, `plan-critic.md`, `security-auditor.md` and
  `implementer.md`: one rule for the `Report:` line; the generated `codex/agents/*.toml` comes from
  `build.py`;
- `plugins/agents-core/skills/execute-plan/references/briefs.md`, step 5.4 and step 6 of `SKILL.md`,
  `references/runtime-claude.md`;
- `plugins/agents-core/skills/subagent-protocol/SKILL.md`;
- `plugins/agents-core/hooks/tests/test-hooks.sh`;
- `task_run.py` tests: they are run, and the module stays unchanged.

Shape:

- the hook grows by at most 25 lines;
- each agent file grows by at most 3 lines;
- `briefs.md` stays the same size or shrinks.

Steps:

1. **The rule applies only when the brief names `Report: <path>`.** The agent then ends its reply
   with the status block plus a `Report: <path>` line. Without a `Report:` line in the brief, the
   reply is the report, as today. `at task run` names no `Report:`, so `card_body` and
   `findings(reply)` in `task_run.py` behave as before.
2. **Save in `require-subagent-status.sh`.** After the status check passes, when
   `last_assistant_message` has a `Report: <path>` line, the hook writes the whole message to that
   path, when all of these hold:
   - the path is relative, ends in `.md`, has no `..` part, and sits under
     `docs/tasks_manager/_runs/` or `docs/_plans/_runs/` of the hook's cwd repo;
   - its directory exists.
   Anything else is skipped silently: the hook fails open, and the orchestrator saves the reply.
   A harness whose `SubagentStop` input has no `last_assistant_message` also fails open.
3. **Orchestrator.** Step 6 says the hook saved the reply to its file: the orchestrator checks the
   file exists, keeps the verdict block in mind, and opens the file only to adjudicate a finding or
   to write `findings-R.md`. When the file is missing, it saves a background agent's reply from the
   agent's output file with one `jq` line (`references/runtime-claude.md`), never by retyping. Peer
   runs point at their `--out` file and never copy it.
4. **Briefs.** `briefs.md`: every review and implementer brief names `Report: <phase-N/...md>`.

Checks:

- `test-hooks.sh`:
  - a reply with `Report: docs/_plans/_runs/x/phase-1/review.md` is written to that file, byte for
    byte;
  - an absolute path, a `..` path, a non-`.md` path, a path outside `_runs/` and a missing directory
    are each skipped, and the stop still passes;
  - a reply without the status block is sent back as today and nothing is written;
  - a reply without `Report:` writes nothing.
- `bash scripts/tests/test-at.sh`: the `task run` tests still pass unchanged.
- `build.py --check` passes.

### Phase 5: schedule long jobs, share resources by lease (findings 5 and 6)

Files:

- `plugins/agents-core/skills/execute-plan/SKILL.md`, the run step for long jobs;
- `plugins/agents-core/skills/unattended-run/SKILL.md`
- `plugins/agents-core/seed/AGENTS.md`: one sentence under "Wait in the shell".

Shape: at most 14 lines added in total.

Steps:

1. **Schedule a batch of long jobs.** Before a batch of jobs that each take more than about 5
   minutes:
   - list the jobs and the resource each holds;
   - run the jobs that share no resource concurrently, up to that resource's limit;
   - write `Schedule: <steps, wall time each, total>` to `state.md`;
   - tell the owner the total;
   - re-estimate when a step runs more than 30% over.
2. **Leases.** A resource another session may use is taken with
   `at lease run <resource> --ttl <estimate × 1.5, in seconds> -- <command>`.
   - Exit 3 means the lease is held. Wait in a background shell loop
     (`until at lease run …; do sleep 60; done`), never by messaging the holder.

Checks: one reviewer, plus the skill line-count check in `run-all.sh`.

### Phase 6: one reviewer for docs-only phases (finding 7, decision D3)

Files:

- `plugins/agents-core/skills/execute-plan/SKILL.md` step 6
- `plugins/agents-core/skills/subagent-protocol/SKILL.md` §"Review round"

Shape: at most 4 lines added in total.

A phase whose diff touches only docs, plans or run files gets one `reviewer` `Stage: both`. A peer
run is added only when `agents.peerRequired` asks for it.

Checks: one reviewer.

### Phase 7: release

1. `scripts/release.sh 1.19.5`. The CHANGELOG entry says:
   - how to add the status-line row by hand;
   - how to set a notify command;
   - what `agents.contextBudget` does.
2. Push only on the owner's yes.
3. Run `at update`, then `at init` in the downstream repo, then restart its sessions.

## Order

Every phase from 1 to 6 edits `execute-plan/SKILL.md`. Phases 1, 2 and 3 also share `at.py`, and
Phases 1 and 3 share `run-guard.sh`. So the phases run one after another in one session, with no
lanes, in the order 1, 2, 3, 4, 5, 6, 7.

## Decisions

- **D1.** Taken as recommended, then narrowed after review. A hand-off notifies the owner to run
  `/clear` and `/agents-core:execute-plan <ids>`. The watcher never starts a fresh session itself:
  a second writer on one `state.md` is worse than a wait for the owner.
- **D2.** The `Write` fence in `block-write-sensitive.sh` matches the scoped `agent_type`. Bash
  stays unfenced, as it is today.
- **D3.** Yes, docs-only phases get one reviewer.
- **D4.** The context budget defaults to 150000.

## Risks

- **The transcript format can change.** `last_context` then returns None and the guard fails open.
  A test pins this.
- **Refusing `at task brief` blocks phase starts.** The refusal text says how to clear it: hand off,
  or the owner deletes `<session>.ctx`.
- **Repos with their own `statusline.sh` never get the run line.** `at task status` covers them.
- **Reviewers gain `Write`.** It is fenced to `_runs/*.md`. Their Bash was already unfenced.

## Execution log

- 2026-11-30: run opened at base 8c6b2a0, mode large (7 phases, hook configuration); D1-D4 taken as
  recommended.
- 2026-11-30: architecture review: plan-critic REVISE (4 blocking), Codex REVISE (3 blocking). The
  plan was revised as follows:
  - the question is a `Needs you:` line on a `WAITING` stop;
  - the context guard runs on PostToolUse and PreToolUse;
  - a supervised session is skipped;
  - the D1 watcher branch is cut, and HANDOFF is never resumed;
  - the report rule applies only with a `Report:` line, and `task_run` is unchanged;
  - the substance check is added;
  - the lease `--ttl` and wait loop are added;
  - `Shape:` lines are added;
  - the Order section is corrected.
- 2026-11-30: phase 1 done: `Needs you:` line on a WAITING stop notifies once per question (kind ASK); `at doctor` warns when notifications are off in a repo with a run state; ask/execute-plan rules. Review PASS (3 minor: 2 fixed, 1 ruled). Size +59/-3. See docs/_plans/_runs/run-cost-and-owner-signal/phase-1/.
- 2026-11-30: phase 2 done: `at task status [<id>]` prints one line per run (committed/total, current row, last Note, last stop); `at run-guard status --line` and the seed statusline show the session run; session-written text is stripped of control bytes, marker state paths outside the repo/worktrees are ignored. Review FAIL (C1 I1 M2) then fix 1, re-review PASS (3 minor: 2 fixed, 1 ruled). New Python 104 lines (ceiling ~90, overrun ruled). See docs/_plans/_runs/run-cost-and-owner-signal/phase-2/.
- 2026-11-30: phase 3 done: `sup_digest.last_context` tail reader; `at run-guard context`; hooks/context-guard.sh notes after a commit past the budget (writes `<session>.ctx`) and refuses `at task brief` or a hand-written `phase-*/brief.md` while `.ctx` exists; unsupervised `Run: HANDOFF` let through with `kind=HANDOFF` and a notification; run_watch never resumes a HANDOFF (and stays silent on a supervised one). Reviews spec/quality/security PASS, 6 findings fixed in round 1, re-review PASS. D1 outcome: the watcher only notifies. See docs/_plans/_runs/run-cost-and-owner-signal/phase-3/.
- 2026-11-30: phase 4 done (revised design, D5): require-subagent-status.sh saves a reply that names `Report: <path>` byte for byte to a new .md under `docs/{tasks_manager,_plans}/_runs/` (never overwrites, never state.md, resolved dir must stay inside docs/); agent cards, briefs, task_brief.py and execute-plan say the reply is the report; `Report path:` (at task run) keeps the old write-the-file contract; a jq fallback saves a background reply. Reviews: spec/quality FAIL, security PASS; fix round 1 (8 findings), re-reviews PASS; macOS path resolution fixed by the orchestrator. See docs/_plans/_runs/run-cost-and-owner-signal/phase-4/.
- 2026-11-30: phase 5 done: execute-plan step 5.9 schedules a batch of long jobs (`Schedule:` line, owner told the total, concurrency up to each resource's limit, re-estimate at 30% over) and takes shared resources with `at lease run --ttl <estimate × 1.5, minutes>`, retrying only on exit 3 in a background loop; unattended-run and seed AGENTS.md point at it. Correction: `--ttl` is minutes. Review FAIL (retry loop reran failing jobs forever; missing limit), fixed by the orchestrator, re-review PASS. +11 doc lines.
- 2026-11-30: phase 6 done: a docs-only phase (docs, plans or run files) gets one `Stage: both` reviewer at any size; a peer joins only when `agents.peerRequired` is set (execute-plan step 6, subagent-protocol §"Review round"). Review PASS, 1 minor fixed.
- 2026-11-30: final review: Claude unanchored PASS (2 I, 2 M), Codex peer FAIL (1 C, 1 I). One fix wave: the hook saves a corrected reply on the second stop; report-producing agents run in the background, an unsaved foreground reply is re-requested, never retyped; a run whose guard cannot arm (Codex) keeps the budget by hand and ends on `Run: BLOCKED context budget …`; the generated brief labels `Report file:`. Ruled: `echo git commit` false positive (only past budget), POSIX at(1) on the status-line PATH (fails safe). See docs/_plans/_runs/run-cost-and-owner-signal/final-*.md.
- 2026-11-30: phase 7 done: 1.19.5 released (87e71ea, tag v1.19.5) and pushed on the owner's yes; `at update` run; downstream `at init` committed locally (not pushed). Run complete.
