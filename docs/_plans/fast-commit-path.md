# Plan: a fast, parallel path from implementer done to commit

Status: decided 2026-12-18 by colloquium (five seats: Minimalist blind, Advocate, Breaker, Outsider for the
owner, Codex peer; separate judge). Evidence and the full decision with its dissent are kept outside the repo,
under the owner's `.local/` (downstream thread analyses).

## Why

An analysis of about 170 downstream agent threads (one month, one multi-repo project) found:

- A phase took 16-60 min from "implementer done" to commit, sometimes 240 min. Most of it was the full
  test suite, run 2-4 times per phase and before the Codex peer started; Codex itself took 1.5-5 min.
- Blocking `AskUserQuestion` calls held runs for about 185 h in total, most with a "(Recommended)" option,
  while other work was ready. The owner typed "keep working", "status", "run it in parallel", "push" over
  400 times.
- Peer review loops did not converge (up to 39 Codex runs on one small task), each round patching one finding.
- Parallel full suites from several sessions on one host caused OOM kills (exit 137) of other sessions'
  reviews and builds.
- Root cause of "fixed upstream, still happens downstream": `at update` refreshed only the user-scope records and
  the current project's record. Other project-scope install records kept old versions (1.19-1.32), so the
  downstream hub and its worktrees ran old skills and an old `at` long after 1.33-1.35 shipped.

## Owner rulings (2026-12-18)

- Code phases in large mode get two Claude reviewers (spec+quality, what-breaks) and the Codex peer, all started
  at once. Docs-only and small phases keep one reviewer.
- A phase commits on scoped checks. The full suite runs once per task, before push, unless the task file marks a
  phase as needing it.
- Everything that can run in parallel starts in parallel without the owner asking.

## Status after 1.36.0 (2026-12-18)

1.36.0 shipped the task-level half of change 3: the final round (checks, blind validator, unanchored reviewer,
peer, 2-3 focus seats) starts in one message, the findings become one frozen list with one repair and one peer
re-run, and `at peer cap --early` ends a gate on `no new reproduced [C]` or an owner ruling. The seed gained
"Parallel by default". Still open: the phase-level pass (step 5 of execute-plan reviews, then fixes, then reruns
the required suite after each repair), and changes 2, 4, 5 and 6.

Change 1 finding: a linked git worktree loads plugins through its main checkout's install record (a worktree
whose own record said 1.28.0 loaded 1.32.0, the main checkout's version), so a record at a worktree path is dead;
`at update` and the drift check skip it.

## Changes, in order

Change 1 lands and is verified first; changes 2-5 may be built in parallel after it.

1. **Rollout reaches every install record.** `at update` re-pins every Claude install record of each
   agents-template plugin: the user record and each project record whose path still exists (run from that path
   with `--scope project`); it reports records whose path is gone. `at doctor --drift` and the session-start
   line name stale project records anywhere on the machine, not only the current repo.
   Done when: after `at update`, no live install record is behind the marketplace, and a fresh downstream
   session reports the marketplace version for the CLI, the skills and the hooks.
2. **Default heavy-command lease.** A default resource declaration for full test suites and heavy builds on the
   existing auto-lease hook (`hooks/resource-lease.sh`, `lib/lease.py`); worker counts capped. No sharding
   (`-n auto`, jest workers) without a declaration covering the command. No new memory-cap mechanism.
3. **One parallel verification pass per phase.**
   - When the implementer returns: freeze the tip; start every reviewer the gate requires, the peer where it is
     required, and the scoped checks, all at once. No commit until every required reply is in.
   - A reviewer that does not reply: park that gate, keep independent lanes going, keep the repair allowance;
     its late findings join the scoped re-review.
   - Merge findings by site, never by class; keep each distinct failing input. One fix round fixes them all.
     The re-review covers the fix delta (Claude and peer in parallel) with scoped tests.
   - Full suite once per task through the lease (see rulings). A check reruns only when a repair changed its
     inputs; no packaging worker reruns tests the implementer just ran.
   - `at task brief --check` rejects a full-suite command in a fix-round brief.
   - No automatic baseline forgiveness: failing evidence stays on record; accepting evidence loss needs the
     owner's quoted ruling. No reachable-path repro bar on peer findings; when the peer asks for a check, the
     execution worker runs it.
   Files: `execute-plan/SKILL.md` (verification and commit steps), `references/review-gates.md`,
   `references/briefs.md`, `subagent-protocol` review round, `lib/task_brief` check.
4. **No stop in an authorised run.** While the run guard is armed and unblocked work exists,
   `hooks/coordinator-tools.sh` refuses `AskUserQuestion` and tells the agent to park `Needs you:` and continue.
   The agent self-rules (logging `Ruling:`) only on review-cap and fix-or-defer questions; baseline acceptance,
   merges and evidence loss stay owner-only and parked. `AskUserQuestion` is allowed when no unblocked work is
   left.
5. **Lane refill.** execute-plan and execute-parallel start every ready wave from `at task waves` at launch and
   refill a free slot as soon as the next unit's dependencies clear, within the lease limits. Closeout runs tests,
   final reviewers, spec-validator and ledger work together.
6. **Notification gaps, after change 1 is live.** First trace whether the shipped `WAITING` notify
   (`hooks/run-guard.sh`) and the supervised stall notice fire downstream; then add only confirmed gaps: a
   phase-committed notice with an ETA for unsupervised runs, and a notice when a finished run's delivery stalls.

## Deferred

- `at ship` merge-up and version-file conflict resolution: push/PR closeout (1.34) never ran downstream; revisit
  if delivery prompts persist after change 1.
- Cross-gate peer cap and forced structural fix: every observed loop ran before owner-only `--new-gate` (1.35);
  revisit if runs on 1.35+ still exceed 2 peer rounds per gate.
- Supervisor landing on a dirty hub and parked workers holding slots.

## Follow-ups found while building 2-6

- The scripted driver (`at task run --lanes N --check <cmd>`, `lib/task_run.py`, `lib/task_lanes.py`) still runs
  its check before every phase commit and runs lanes wave by wave, waiting for every lane before merging. Port the
  phase-level pass and refill to it.
- `at job run --name <name>` collided across two parallel lanes in different worktrees: `at job wait` found another
  checkout's job of the same name (the 1.36 cross-checkout lookup). Scope a name to its checkout, or refuse a
  duplicate live name.
- `Suite: required` is read by the agent only: `at task phase commit` runs the phase's `Checks:` and does not
  check that a full-suite result exists for a marked phase.
- The stale-cache warning (`installed_behind`) still reads `~/.claude` when `CLAUDE_CONFIG_DIR` points elsewhere.
- `sup_watch` treats an unparseable `AGENTS_NOTIFY_CMD` as notify on, while `at notify` sends nothing; use the
  shared `notify_command()`.
- A full suite hidden in `bash -c '...'` or a shell variable is not seen by the `suite` guard (documented limit).

## Dissent (recorded)

The Minimalist held that rollout, overlap and notify alone suffice and the hook, refill and enforcement work can
wait. It is right if runs on 1.35+ (after change 1, before 3-5) show fix rounds under 10 min, no full suite inside
a fix round, and no stops on questions.
