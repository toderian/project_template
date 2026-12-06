# Plan: less friction in plan runs (1.30.0)

Status: revised 2026-12-06 after plan-critic round 1 (REVISE; report `_runs/template-run-friction/architecture-review.md`);
four blocking and five non-blocking findings handled below. The owner approved the item list; the coordinator
ruled on the findings.

Sources:
- `docs/_plans/_runs/push-yes-and-context-followups/final/followups.md` and the phase followup files it points to.
- The owner-approved review of that run (ten items, R1 to R10 below).

## Decisions

- Decision: one commit on master after tag v1.29.0 is acceptable (the closeout report commit of P1).
- Decision: the autocompact probe (R10) does not gate 1.30.0; it moves to Owner actions.
- Decision: R1 is folded into P1; no hook change. Closeout commits `RUN/replies/`, so the tree is clean before a release.
- Decision: R5 (worktrees) and R6 (plan paths) get no phase here; see Deferred.

## Why

Each row was checked against the code at HEAD 58b1565, then against the critique.

| # | Item | Verified | Result |
|---|---|---|---|
| R1 | Over-cap replies dirty the tree | `cap_check` saves to `<run dir>/replies/`; `release.sh:54` refuses a dirty tree. Moving them to the guard dir would lose evidence (that dir is purged after a day, `require-subagent-status.sh:129`) | folded into P1: commit them |
| R2 | `final/release.md` untracked | no script writes it; the coordinator writes it after the last commit | P1: closeout step, plus commit the untracked files now |
| R3 | Tool gate outlives the receipt | the fence ends only on `kind=DONE`, written by the next Stop | P2: the fence checks the receipt itself |
| R4 | Reviewer reply not saved | silent skips in the save path; cause unknown | P6: diagnosis first |
| R5 | Worktree commands | `agents-core:execute-parallel` (lanes, `git worktree add`/`remove`, merge) and `lib/task_lanes.py` exist; `git apply --3way` would break its rule that lanes merge so SHAs stay valid | dropped; pointer already exists |
| R6 | `at task phase` on a plan path | `Runner.__init__` hard-codes `load_task` and `RUNS_DIR / taskid` (`task_run.py:867-868`); every step builds a Runner | deferred |
| R7 | Peer found missing at final review | `peer.doctor_findings` exists; `at run-guard arm` does not call it | P5 |
| R8 | Dead Codex `Agent` matcher | `hooks.codex.json:22`; the only dead matcher | P3 |
| R9 | Small fixes | deny message at `block-dangerous-git.sh:288` prints bare `at grant rule`; the PARKED command path near :299/:301 is unquoted; `AGENTS_CODEX` is undocumented. The `context-guard.sh` column-2 point is dropped: status in column 2 is the documented format (`plan_receipt.py:44`, `run-open.sh:23` assume it too) | P4 without the `context-guard.sh` part |
| R10 | Autocompact | no phase touches what the probe tests | Owner actions |

## Scope

In: P1 to P6 and release 1.30.0.
Out:
- Moving or capping replies differently; any `settings` or `autoCompactWindow` change.
- Other `grants.py` advisories (`v2` branch form, "go to master" accept, "no" list gaps): rare, documented.
- Absolute `Report:` paths: only if P6 finds them to be the cause.
- The `Agent` pre gate for Codex (it never fired).

## Deferred

- R6, `at task phase ...` on a plan path: `Runner.__init__` hard-codes the task path (`task_run.py:867-868`) and
  every step builds a Runner, so the change is inside `Runner`. It belongs to the plan "plain plans through
  `at task run`" that the 1.29.0 plan already names. No phase here.
- R5, worktree commands: `agents-core:execute-parallel` and `task_lanes.py` already cover it, and
  `execute-plan/SKILL.md` lines 91 to 96 already point parallel waves at it, so no pointer is added.

## Done when

- `git status --porcelain` is empty after P1 and after every later phase; the 1.29.0 run's `final/release.md` and
  `replies/abe1b051404beae68-1.md` are committed; `execute-plan` closeout says that reports written after the last
  commit and `RUN/replies/` files are committed before a release.
- A coordinator whose standalone plan has a current plan receipt can use Bash and Write without waiting for a
  Stop; an armed plan without one, or with a state file changed after it, stays fenced. Tests cover both.
- `hooks.codex.json` has no `Agent` matcher; `build.py --check` passes.
- The deny message and the PARKED command print a full, quoted command; `AGENTS_CODEX` has one documented line.
- `at run-guard arm` prints one peer line (enabled and unavailable, or not enabled).
- P6 ends with a note naming the cause (with a replay), or "not reproduced" with what was checked; a fix only
  with a found cause.
- `bash scripts/tests/run-all.sh` passes; 1.30.0 is released with a CHANGELOG entry dated by `date`.

## Existing solutions (searched)

- `hooks/require-subagent-status.sh`: saves replies under the run dir (P1 keeps it); the guard-dir marker purge
  is why moving them was rejected.
- `agents-core:execute-parallel`, `lib/task_lanes.py`: worktree lanes (R5).
- `hooks/lib/run-open.sh`, `lib/plan_receipt.py` `confirmed`: the receipt check P2 reuses.
- `lib/peer.py` `doctor_findings`, `configured`: P5.
- `scripts/build.py` `render_codex_hooks`: P3 filters there, as it already drops Claude-only commands.

## Phases

Execution: parallel (waves: 1: P1, P2, P3, P5; 2: P4; 3: P6) — wave 1 phases have disjoint files; P4 and P6 share
`hooks/tests/test-hooks.sh` with P2, so they follow it in sequence: P4 after P2, P6 after P4 (P6 also reads P1's
closeout change). Parallel phases run as `agents-core:execute-parallel` lanes. Phases that share a file never run
in the same wave.

Files per wave (all under `plugins/agents-core/` unless a full path is given):

| Wave | Phase | Files touched |
|---|---|---|
| 1 | P1 | `skills/execute-plan/SKILL.md`; commits the untracked `docs/_plans/_runs/push-yes-and-context-followups/final/release.md` and `.../replies/abe1b051404beae68-1.md` |
| 1 | P2 | `hooks/coordinator-tools.sh`, `hooks/tests/test-hooks.sh` |
| 1 | P3 | `scripts/build.py`, `hooks/hooks.codex.json` (generated) |
| 1 | P5 | `lib/at.py`, `scripts/tests/test-at.sh` |
| 2 | P4 | `hooks/block-dangerous-git.sh`, `skills/execute-plan/references/context-budget.md`, `hooks/tests/test-hooks.sh` |
| 3 | P6 | `hooks/require-subagent-status.sh` (only with a found cause), `hooks/tests/test-hooks.sh`, the note under `docs/_plans/_runs/template-run-friction/` |

Overlaps: `test-hooks.sh` (P2, P4, P6) is the only shared file; `execute-plan/SKILL.md` is P1 only; `at.py` is P5 only.
Every phase is independently committable.

### P1 (R1, R2) — Closeout leaves a clean tree [x] 92e9b96

Shape: `execute-plan/SKILL.md` at most +4 lines; two existing files committed.

- Closeout text: before a release, the coordinator commits every report written after the last commit (the
  release report) and every file under `RUN/replies/`, as `docs: record the <X.Y.Z> release`, so
  `release.sh`'s clean-tree check passes. No script writes `final/release.md`, so no hook changes.
- This phase commits the two untracked files named in the table (add those paths, then commit).
- Check: `git status --porcelain` empty.

### P2 (R3) — The tool gate ends on a plan receipt [x] 064d4d8

Shape: `coordinator-tools.sh` at most +6 lines; two tests.

- After the DONE check, when the marker is well-formed, holds only `state` lines and every state file passes
  `python3 lib/plan_receipt.py <state.md>` (a current receipt, not necessarily committed: `plan_receipt.py:96`
  accepts an uncommitted one), the gate exits 0. The task path is untouched.
- Accepted race: the Stop path also waits for a running Claude worker (`run-guard.sh:242-247`); a tool call
  cannot see background tasks, so the fence may open while a closeout worker still runs. No new hole: only
  `at run-guard plan-receipt` writes the line (it prints, the worker appends), and the coordinator cannot add it.
- Tests: a receipt-closed plan lets Bash and Write through; no receipt, or a state file edited after it, stays fenced.

### P3 (R8) — Codex gets no `Agent` matcher [x] 30a4404

Shape: `scripts/build.py` at most +3 lines; the generated file loses one group.

- `render_codex_hooks` drops groups whose matcher is `Agent`.
- Check: `python3 scripts/build.py --check`.

### P4 (R9) — Small fixes [x] 7a856c3

Shape: at most +6 lines in total; one test per code fix.

- `block-dangerous-git.sh` (deny message, line 288): print the full rule command with the hook's own plugin path.
- `block-dangerous-git.sh` (PARKED command, near line 299 to 301): quote the plugin path.
- `references/context-budget.md`: one line: `context-guard.sh codex` sets `AGENTS_CODEX`, which keeps Codex on the
  pre-coordinator budget rule.
- Rejected: the `context-guard.sh` `inflight` column change (documented format).

### P5 (R7) — Peer state at arm time [x] aa21d60

Shape: `at.py` at most +8 lines; one test in `test-at.sh`.

- `at run-guard arm` prints one line from `peer.doctor_findings` when peer checks are configured but
  unavailable, and `peer checks: not enabled` when none are configured. Output only.
- Not done: refusing to arm.

### P6 (R4) — Why a reviewer reply is sometimes not saved (diagnosis first) [x]

Shape: one note; a fix only after a found cause, at most +10 lines in `require-subagent-status.sh`, with a test.

1. List each silent skip of the save path: `Report:` before the `## Status:` line; a Status form `STATUS_RE`
   does not match; the target file exists (`set -C`); the directory is missing (`cd -P` fails); a path outside the
   two prefixes (absolute, `./docs/...`); a cwd that is not the checkout or a `code_repo` root; an `agent_type`
   that is not a role card, which never saves a `Report:` (`require-subagent-status.sh:92-94`).
2. For `phase-4/re-review-1.md` and the earlier case, read the brief's `Report:` line and the subagent
   transcript, match them to a skip, and replay the real `last_assistant_message` through the hook with
   `AGENTS_RUN_GUARD_DIR` set to a scratch directory.
3. Write the note: cause with the replay, or "not reproduced" with what was checked.
4. Only with a cause: the smallest fix and a test; without one, no code, and the note says what to log.

## Owner actions

1. `at update` and a restart after 1.30.0.
2. Autocompact (R10, outside the release): on a live session verify the 110k armed-coordinator budget fires,
   record the statusline percentage when compaction fires against `research-autocompact.md` §1, and whether a
   worker ID or decision was lost; then pick option A (config only), B (plus a PreCompact hook) or C (handoff
   instead of compaction). Nothing is applied by this plan.

## Checks

Each phase: `python3 scripts/build.py` if a source changed, then `bash scripts/tests/run-all.sh`; P3 also
`build.py --check`. Release: run `date` before the CHANGELOG heading, the Codex pin equals the installed CLI,
`scripts/release.sh 1.30.0` as a background job, tree clean first (P1 makes that true).

## Risks and unknowns

- P2 ends the fence on a file check; the accepted worker race is above.
- P6 may end "not reproduced"; that is allowed.
- P1 adds one commit after the release tag; pushing it is a normal push.
- Figures come from reading the code, not from running it.

## Critique history

- 2026-12-06 plan-critic: REVISE (composite 2.2; `_runs/template-run-friction/architecture-review.md`). Blocking:
  P1 loses evidence (guard dir purged); P2 left the tree dirty (a replies file untracked); P9 hits its own halt
  rule (`Runner.__init__`); P8 rebuilds `execute-parallel`. Resolution: P1 folded into P2 as the new P1; the
  replies file is committed; plan-path phase deferred; worktree phase cut. Non-blocking: P3 wording and worker
  race taken (accepted race recorded); `context-guard.sh` fix rejected (documented format); P10 moved to Owner
  actions; P7's missed skip added; parallel lanes named. Line numbers corrected to :288 and :299 to :301.
