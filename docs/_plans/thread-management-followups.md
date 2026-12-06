# Plan: thread management follow-ups (1.27.1)

Status: executed 2026-12-06; review PASS; released as 1.27.1.

Source: the execution run of `docs/_plans/subagent-token-efficiency.md` (released as 1.27.0 on 2026-12-06). Five
gaps showed up while the coordinator ran workers and reviewers. The owner's direction (2026-12-06): "i like the
approach of having them online and sending data again if anything is wrong, so the orchestrator continues the
same thread".

## Why

| # | Gap seen in the run | Cost in that run | Cause in the template |
|---|---|---|---|
| G1 | Resume is the rule only for implementer fix rounds and failed threads; other follow-ups read as "dispatch fresh" | each fresh worker re-reads the checkout and state (11-40k tokens first call) | `dispatch-first/SKILL.md:90` limits resume to a failed thread; `execute-plan/SKILL.md:188-189`, `rungs.md:7`, `runtime-claude.md:59-63` and `subagent-protocol/SKILL.md:94` say dispatch or re-dispatch fresh; nothing covers the execution worker across integration, commit and closeout |
| G2 | Workers wrote `pgrep -f … ; sleep` loops to wait for the 5-minute `run-all.sh`; `pgrep -f` matched its own command line, the helper hung to the 600 s limit, and finished workers sent repeat notices | four hung helpers, repeat notices, one confused status report to the owner | neither `agents/execution-worker.md` nor `agents/implementer.md` says how to run a command longer than the foreground limit; the rule is in `context-budget.md:23-28`, which a worker never loads |
| G3 | No reviewer report file was saved (`phase-*/review.md`, `final-review.md`); verdicts exist only in `state.md` | no evidence files for five reviews | Read from the 1.27.0 transcript: the coordinator sent absolute `Report:` paths (`/home/…/docs/_plans/_runs/subagent-token-efficiency/phase-N/review.md`). `require-subagent-status.sh:69-76` accepts only repo-relative paths beginning `docs/tasks_manager/_runs/` or `docs/_plans/_runs/`, so the absolute path never matched and was skipped silently. The no-ledger case (no `at task phase package` to print the path) is why the coordinator wrote its own path form |
| G4 | The armed coordinator could not call `ListAgents` (owner asked which threads were alive) and could not write a memory file | one owner question answered from memory; one lesson not saved until the run ended | `coordinator-tools.sh:23` allow-list lacks `ListAgents`; `Write` and `Edit` fall to the default deny at `:143` |
| G5 | `scripts/release.sh 1.27.0` refused at the very end: untracked `reports/`, `research_notes/` and two patch files | one extra worker round after all phases were done | `release.sh:79-82` requires an empty `git status --porcelain`; no execute-plan text says to check the last step's gates at the start of the run. `reports/` and `research_notes/` were created 2026-11-25 (stat), before the run directory (2026-12-05), so they predate the run. The release worker removed two patch files it reported as untracked; `.gitignore:23` (`docs/_plans/_runs/**/*.patch`, added 2026-11-26) already ignores that pattern, so the exact blocker beyond `reports/` and `research_notes/` is unconfirmed |

## Scope

In:
- P1 text and cards: the resume rule (G1) in five places, the long-command line in the two worker cards (G2), the
  report contract in `subagent-protocol` (G3), the defer-memory line (G4), the last-step preflight and closeout
  lines (G5).
- One allow-list token: `ListAgents` in `coordinator-tools.sh` (G4), with its test word.
- Release 1.27.1.

Out:
- Codex driver resume (`codex exec resume` in `lib/task_run.py`): hook trust and flags on resume are unverified.
- Codex repairs stay fresh (`runtime-codex.md:54,71-73` reuse a worker only for a clarification on the same
  evidence revision); changing that needs the unverified Codex resume.
- A Bash hook that denies `pgrep -f` or sleep loops: the job recipes in `context-budget.md` use `sleep` inside
  `at job run`, so a deny rule needs exceptions. Add it only if the card line does not stop the loops.
- Status hook changes (absolute paths, directory creation, a skip message): an absolute path is a deliberate
  skip; `test-hooks.sh:913,916` pins a missing directory as skipped; the phase directory already exists before
  review (`phase-N/brief.md` is written first); the hook exits 0 and Claude Code does not show stderr of a hook
  that exits 0, so a skip message would never be read.
- Coordinator `Write` to the memory directory: a path fence in the hook for a rare need.
- `release.sh --check`: `--dry-run` already reaches the same gates.
- The five minor findings of the 1.27.0 final review, except the brief-line injection, which stays a note.
- Backfill of CHANGELOG entries 1.25.1-1.26.1.

## Done when

- `dispatch-first/SKILL.md:90` states the rule once; `execute-plan`, `subagent-protocol`, `runtime-claude.md` and
  `rungs.md` follow it in one clause each and no line of them still says "dispatch fresh" for follow-up work (the
  Codex runtime reference is excluded):

  > Follow-up work for a role goes to the thread already dispatched for that role and lane (checkout) in this
  > session, by id. Start a fresh thread only for: reviewers and other independent judges; a change of model or
  > effort (implementer round 3, the structural round, a `--variant` change); a new phase (the implementer starts
  > fresh per phase; fix rounds and clarifications resume it); a thread that returned past its context budget; a
  > new session; a dead thread. Execution worker: reuse the idle execution worker of the run in this session; start
  > a second only while the first is busy or for another lane's checkout.

- Both worker cards carry the long-command line; `build.py --check` passes with the regenerated Codex cards.
- The report contract in `subagent-protocol/SKILL.md:59-65` says the `Report:` path is repo-relative and begins
  `docs/tasks_manager/_runs/` or `docs/_plans/_runs/`, gives the no-ledger form, says an absolute path is not
  saved, and points at `runtime-claude.md` §Failure handling for a missing file.
- `ListAgents` passes the armed coordinator gate (hook test).
- `execute-plan/SKILL.md` says the coordinator saves memory after the run closes.
- `execute-plan` says: when the run ends in a release or another gated command, run its dry run or gate check
  before the first dispatch; and the execution worker leaves no untracked run output (`git status --porcelain`
  empty) before the final step.
- `bash scripts/tests/run-all.sh` passes; 1.27.1 is tagged.

## Approaches compared

### G1 — resume by default

| Approach | Size | Risk | Verdict |
|---|---|---|---|
| A. The rule below is written once, replacing the failed-thread-only line at `dispatch-first/SKILL.md:90`; four other places get a one-clause change that follows it | net 4-6 lines, 5 files, no tests | context grows in a long-lived thread; the 150k line of 1.27.0 bounds it | take |
| B. A plus the execution-worker reuse clause in `runtime-claude.md` | +3-4 lines | a stale id after a session change; `runtime-claude.md` already says a new session ignores the id | take: it is the owner's stated preference and the run's largest repeat cost |
| C. Codex driver resume in `task_run.py` | about 30 lines plus tests | unverified CLI behaviour | defer |

The rule, written verbatim once at `dispatch-first/SKILL.md:90` (the other edits cite it, they do not copy it):

> Follow-up work for a role goes to the thread already dispatched for that role and lane (checkout) in this
> session, by id. Start a fresh thread only for: reviewers and other independent judges; a change of model or
> effort (implementer round 3, the structural round, a `--variant` change); a new phase (the implementer starts
> fresh per phase; fix rounds and clarifications resume it); a thread that returned past its context budget; a new
> session; a dead thread. Execution worker: reuse the idle execution worker of the run in this session; start a
> second only while the first is busy or for another lane's checkout.

Fresh stays mandatory for reviewer, security-auditor, spec-validator and plan-critic (independence) and for a
change of model or effort. The execution worker is not one per run by rule: reuse serialises bookkeeping, so
a second worker starts while the first is busy.

### G2 — worker wait loops

| Approach | Size | Risk | Verdict |
|---|---|---|---|
| A. One line in both cards: "A command over two minutes: `at job run --wait --name <slug> -- <cmd>` with Bash `timeout: 600000`; on exit 124 call `at job wait <slug>` again. No `pgrep`, `sleep` or `until` loop in a Bash call outside `at job run`. A job longer than a few waits: `agents-core:subagent-protocol` §Long jobs." | 3 lines per card plus generated tomls | none found; the card is the only text every worker sees | take |
| B. Deny rule in `block-dangerous-bash.sh` | about 15 lines, 6 tests | false positives on the job recipes | only if A fails in the next run |
| C. New wrapper command | 0 | `at job run --wait` is the wrapper | none needed |

### G3 — reviewer reports not saved

Cause (read from the 1.27.0 transcript): the coordinator sent absolute `Report:` paths. The hook builds
`/${REPORT}/`, which becomes `//home/…` and cannot match the repo-relative patterns, so it skipped them without a
message. Whether `phase-N/` existed was not the deciding factor; the path form failed first.

| Approach | Size | Risk | Verdict |
|---|---|---|---|
| A. Text in the report contract, `subagent-protocol/SKILL.md:59-65`, the only definition of it: the `Report:` path is repo-relative and begins `docs/tasks_manager/_runs/` or `docs/_plans/_runs/`; for a plan without the task ledger the form is `docs/_plans/_runs/<slug>/phase-N/review.md`; an absolute path is not saved; a missing file after the reviewer returns means `runtime-claude.md` §Failure handling | 3-4 lines, 1 file; `execute-plan/SKILL.md` and `briefs.md` already point at the contract | take |
| B. Hook accepts an absolute path under the root | about 6 lines, test flip | loosens a deliberate fence | reject |
| C. Hook creates the missing directory inside the fence | about 3 lines, 1 test | breaks the pinned skip | reject: `test-hooks.sh:913,916` pins a missing directory as skipped, and the phase directory already exists before review (`phase-N/brief.md` is written first) |
| D. Hook prints one stderr line when it skips a `Report:` path | about 4 lines, 1-2 tests | never shown | reject: the hook exits 0, and Claude Code does not show stderr of a hook that exits 0; a missing file is already caught by the "check the file exists" step (`execute-plan/SKILL.md:203`) and `runtime-claude.md` §Failure handling |

### G4 — coordinator tool gate

| Approach | Size | Risk | Verdict |
|---|---|---|---|
| A. Add `ListAgents` to the allow-list | 1 token, 1 test line | none; read-only | take |
| B. Allow `Write`/`Edit` under this project's memory directory | about 12 lines, 5 tests | path fence errors | reject for now |
| C. One line: the coordinator saves memory after the run closes, or asks a worker for a repo file | 1 line | none | take |

The denied tool name is confirmed from the hook error text of the 1.27.0 run: `PreToolUse:ListAgents hook error`.

### G5 — preflight the last step

| Approach | Size | Risk | Verdict |
|---|---|---|---|
| A. One line in `execute-plan` step 3: run the final step's dry run or gate check before the first dispatch | 1-2 lines | none | take |
| B. `release.sh --check` | about 10 lines, 2 tests | duplicates `--dry-run` | reject |
| C. Ignore untracked files in the release check | 1 token | an untracked file under `docs/` could reach the release | reject |
| D. Closeout line: the execution worker leaves no untracked run output (`git status --porcelain` empty) before the final step | 1 line | none; does not cover older untracked directories | take (one line): cheap insurance |

## Existing solutions (searched)

- `runtime-claude.md:23-30`: implementer fix rounds 1-2 already resume by the id in the `Agent` column of
  `state.md`; a new session ignores the id. P1 extends this rule, no new mechanism.
- `lib/job.py`: `at job run --wait`, `at job wait N --timeout`, default wait 540 s under the 600 s Bash cap, exit
  124 with a "wait again" line. The coordinator may not call `at job run`; workers may.
- `require-subagent-status.sh:61-76`: the save path, its fence and `set -C` (never overwrites).
- `runtime-claude.md:64-69`: the recovery recipe for an unsaved reply; `execute-plan/SKILL.md:203`: "check the file
  exists"; `subagent-protocol/SKILL.md:90-92`: long jobs.
- `coordinator-tools.sh:23`: the allow-list; `test-hooks.sh:1043-1060` pins allowed and denied tools.
- `scripts/release.sh --dry-run`: reaches the clean-tree gate.
- `hooks.codex.json` is generated and has no `coordinator-tools.sh` entry; this plan does not touch `hooks.json`.

## Phases

Execution: sequential — one phase; the hook change is one token and shares the commit.

### P1 — Text, cards and one allow-list token

Shape: net at most +22 lines of text, mostly replacements, across the files listed; `coordinator-tools.sh` +1 token;
`test-hooks.sh` +1 word in the allowed-tools loop at `:1049`; generated Codex cards from `build.py` only.

- G1, each edit with its replacement intent:
  - `dispatch-first/SKILL.md:90`: the rule above, written in full here only, replaces the failed-thread-only line.
  - `execute-plan/SKILL.md:188-189`: "dispatch" becomes "dispatch, or send to the phase's implementer thread when
    one is live"; `NEEDS_CONTEXT` is answered to the same thread.
  - `subagent-protocol/SKILL.md:81`: keep "One module or question per thread" for the first brief and add that a
    follow-up on the same module goes to the same thread; `:94`: "fresh subagent" becomes "the same thread, or a
    fresh one in the cases above".
  - `runtime-claude.md:59-63`: after a cutoff or a missing status block, resume by id first; fresh only if the
    resume fails. One clause beside the `Agent` column rule: reuse the idle execution worker of the run.
  - `rungs.md:7`: "fresh `implementer` per phase" stays (a new phase is a new module) and gains "fix rounds and
    clarifications resume it".
- G2: the card line in `agents/execution-worker.md` and `agents/implementer.md`; `python3 scripts/build.py`.
- G3: the report contract edit in `subagent-protocol/SKILL.md:59-65` only.
- G4: the defer-memory line in `execute-plan/SKILL.md`; `ListAgents` in the allow-list at
  `coordinator-tools.sh:23` and in the allowed loop at `test-hooks.sh:1049`.
- G5: the preflight line in `execute-plan` step 3; the closeout line (no untracked run output before the final
  step) in `agents/execution-worker.md:24`, the integration and closeout line.
- Checks: `python3 scripts/build.py --check`; `bash plugins/agents-core/hooks/tests/test-hooks.sh`;
  `bash scripts/tests/run-all.sh`.

### Release

CHANGELOG heading `## 1.27.1 — <date from date>`; commit this plan before the dry run, since an untracked plan file
fails the clean-tree check; before the first dispatch run `scripts/release.sh 1.27.1 --dry-run` on a clean tree
(this plan's own G5 rule); `scripts/release.sh 1.27.1`; push only after the owner types `release push 1.27.1`.

## Risks and unknowns

- A long-lived execution worker gathers context over a run. The 1.27.0 line (save progress past about 150k,
  return `DONE_WITH_CONCERNS`) bounds it; the coordinator then starts a fresh worker from `state.md`.
- The card line helps only workers on 1.27.1 cards; the owner's active install must be updated (`at update`).
- A resumed thread keeps its earlier context, including a wrong assumption; the coordinator's follow-up must state
  what changed.

## Critique history

- 2026-12-06 plan-critic: REVISE (composite 2.6). Findings: the status-hook stderr line is never shown (hook exits
  0) and directory creation breaks pinned tests `test-hooks.sh:913,916` while not fixing the confirmed cause
  (absolute path); the G1 exception list missed model or effort changes, a thread past its context budget and
  lanes, and left five contradicting lines unedited; one execution worker per run serialises bookkeeping; the G2
  card line forbade the job recipes; the G3 text belonged in one place; G5 needed a closeout line. Resolution: all
  taken; hook work reduced to one allow-list token; one phase.
- 2026-12-06 plan-critic (round 2): PROCEED (composite 3.4). Six text fixes folded in: a new phase added to the fresh cases; Codex repairs left fresh (Out); the rule written once in `dispatch-first` with one-clause edits elsewhere and the Shape ceiling raised to +22; the worker id in `state.md` dropped; Done-when and phase bullets aligned; the patch-file evidence for G5 checked against `.gitignore`.
- 2026-12-06 execution review: PASS, four wording findings (C:0 I:1 M:3), all applied. The reviewer's reply was not saved by the hook because it carried no `Report:` line; recovered from its output file (`phase-1/review.md`). Follow-up for a later plan: make the stop hook or the reviewer card enforce the `Report:` echo.
