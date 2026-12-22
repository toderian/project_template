# Review gates and native repairs

Read this before the first review dispatch of a run (step 5.6) and before any repair (steps 5.7 and 7).

## Effective review decision

The execution worker resolves each gate in the actual code checkout and hub using
`at review-policy --from <claude|codex> --gate <gate> --code-repo <checkout> --code-rev <base> --hub-rev <base>`.
Include the changed paths and criteria. Keep each policy fingerprint and its sources. Honor
owner-written instructions in addition to the resolver. A required peer that is unavailable parks
that push (§"Final peer"). Use the same gate and trusted revisions on resume. A code-aware reviewer cannot satisfy
blind acceptance. After the review use `--record`,
`--criterion`, `--perspective`, `--provider` and `--report` for the worker's exact coverage.
Use `--dedicated` or `--blind` only for dispatches meeting those obligations. Query `--evidence`
before final review, integration or closeout. Reuse matching coverage and run required fresh checks.
Independent sibling integration has its own check.

## Reserve a native repair

The execution worker assigns a stable key to the original findings checkpoint and records it
before starting any repair, including a final fix. Use the existing run's task ID or plan slug,
trusted bases and the complete changed-path set.

```bash
at task objective reserve <task-or-plan> --gate <phase-N|final> --key <repair-id> \
  --from <claude|codex> --code-rev <code-base> --hub-rev <hub-base> \
  --code-repo <checkout> --path <changed-path>
```

Repeat `--path` for every changed path. An optional `--limit` can tighten the resolved limit.
A fresh reservation (exit 0) authorizes one implementation dispatch (in the fan-out repair below: one
implementer per disjoint path area, all in one message). Exit 3 means the execution
worker retrieves the already completed repair report. Exit 4 means a prior reservation is
unresolved. Inspect the worktree and recover its worker reply, or return the checkpoint and the
decision needed. Changing the key, resuming, or increasing the run mode never authorizes a
replacement dispatch. Once the scoped worker actually finishes and its report is persisted, use
`at task objective finish <task-or-plan> --gate <gate> --key <repair-id> --report <worker-report>`.
This records the repair and its evidence. Independent review determines whether it passes.

## Size the phase review (step 5.6)

A report-producing reviewer is read-only and sized to the phase (`agents-core:subagent-protocol` §"Review round"):

- Small mode, every phase: one `reviewer` `Stage: both` → `review.md`. One reviewer per phase is the whole phase
  review: `at check` has already run the mechanical checks, and the final review holds the adversarial passes.
  A peer run joins only at the final review (§"Final peer").
- Large mode: two reviewers, started together: `reviewer` `Stage: spec` → `review-spec.md` (the checklist verdict,
  then quality findings) and `Stage: quality` → `review-quality.md` ("what breaks": failure paths,
  callers, tests that still pass with the fix reverted; it reads `size.md`); a phase whose diff touches only docs, plans or run
  files gets the one `Stage: both` reviewer.
- Both reviewers and the peer where the policy requires it start in one message and every
  reply is in before the commit (SKILL.md step 5); `at task phase commit` runs the scoped checks once. A reviewer
  that does not reply is dispatched once more, with the same `Report:` path; if it still does not, that gate is parked (the row is `blocked`
  for that gate) and no repair opens on partial reports. Merge findings by site, keep each failing input, fix them in one
  round; the re-review (Claude and peer in parallel) reads the fix delta.
- `security-auditor` → `review-security.md`, in parallel, only when the diff touches auth or sessions, input
  parsing, secrets, or an external boundary (network, subprocess or shell, file paths from input); else `n/a`.
  The large triggers of step 0 make a run large; they do not by themselves call the audit.
- Quality reads `size.md`: a flagged file whose growth no checklist item, finding or report line explains is an
  important finding; an unjustified fixture or test-ratio flag is critical (bulk data growth has no logic to
  review); a file that grew in a phase meant to dedup or shrink it is critical. A `Shape:` line under the phase
  heading is checked like a checklist item.

## Final peer (step 7)

Every rung that ends with code commits gets the peer at the final review, small mode too. Run it with cwd = the
checkout that holds the code diff, because `--required` is set per checkout. If it exits 3 and that checkout is
`required`, the push is parked, not the run: the `PARKED:` line gives the retry time, the owner was notified, and
the run writes `Parked: peer review, retry after <time>` in `state.md`, finishes every lane that does not need that
push, and runs the peer again at that time. In `warn` mode (the default where a peer is listed) exit 3 prints a
`WARN` line: the push goes ahead, the PR description says `peer review: skipped (<reason>)`, and no other reviewer
takes the peer's place. A `credits` or `policy` failure sends the owner no notice in `warn` mode: report it in your next status (`agents-core:subagent-protocol` references/peer-check.md). Exit 7 (`RETRY NOW:`) is a first timeout: run the same command again at once with the
`--timeout` it names; only a second timeout in a row parks.
`at task run-state check <TASK-ID> --final` fails when phases are committed, `final-review-peer.md` is missing
and the `code_repo` checkout requires the peer.

## Fan-out round (step 7)

Runs when the code diff spans two or more path areas (for example backend, frontend, tests). A docs-only or
single-area diff skips the seats and keeps the rest of step 7. The aim is one review wait, one repair and one
re-run, in place of a review after every fix.

1. **Seats.** The execution worker of the step 6 message splits the diff's paths into 2-3 disjoint areas and
   writes one brief per area, `final/seat-<n>-brief.md`: the goal sentence, `final/diff.patch`, the seat's path
   list, and "List every finding in these paths in one pass. A `[C]` needs a reproducing input." It starts each
   seat as a job named `seat-<n>`, from the code checkout:

   ```bash
   at peer run --from <claude|codex> --role reviewer --gate phase \
     --brief <run folder>/final/seat-<n>-brief.md --out <run folder>/final/seat-<n>.md
   ```

   `--gate phase` keeps a seat out of the push gate: it uses no gate run, takes no lock and writes no stamp, so
   the seats run beside the peer's whole-range review. With no peer enabled (`at peer status` exits non-zero)
   the coordinator dispatches one native `reviewer` per seat brief as soon as the worker returns the brief
   paths. A seat never parks the push: one that exits non-zero, or has not replied when the peer review ends,
   is dropped.
2. **One list.** When the lanes of step 6 have ended, the execution worker verifies every finding of the
   seats, the peer and the unanchored reviewer against the code and writes the confirmed blocking ones, the
   failed checks and the validator failures as one numbered list in `final-findings.md`. Duplicates are merged,
   a rejected finding gets a `Ruling:`, a non-blocking one goes to `final/followups.md`. The list is then
   frozen: a later review adds to it only a new reproduced `[C]`.
3. **One repair.** One `final` reservation covers the whole list (§"Final repair"). Where the list splits
   into disjoint path areas, dispatch one implementer per area in one message; their reports are joined into
   the one report `finish` records.
4. **One re-run.** After the repair passes its checks and re-review and is committed, run the peer once more
   with `--rerun`. Its brief is the fix diff, the frozen list and every `Ruling:` under "Settled, do not
   re-raise".
5. **End the gate.** A passing re-run stamps the push. One that fails with no new reproduced `[C]` ends the
   loop: file what is open and run `at peer cap --report <last reply> --followup <ID>... --early "no new
   reproduced [C]"`. An owner message to push or open the PR ends it the same way, with `--early "Ruling:
   <the owner's words>"`. A new reproduced `[C]` follows §"Final repair": one more wave where it is
   authorized, else a follow-up; one whose acceptance loses data or evidence is the owner's.

## Final repair (step 7)

When a final check fails, a `(diff)` critical finding is open or a criterion is unmet, the execution worker saves
the failing case in `final-findings.md` and reserves the native `final` gate before dispatch. The standard final
defaults to one repair; further authorized waves go to distinct, reproducible in-scope failures found by
independent re-review. At exhaustion preserve the example and working tree, continue independent work, and notify
the owner when all paths are held, naming the task, gate, consumed waves, evidence and the smallest decision
needed. An unavailable reviewer or peer is a capability blocker and consumes no repair; a missing required
reviewer leaves the gate blocked with its evidence and remaining allowance.

A fresh implementer makes the repair and returns its findings report. The execution worker records `finish` and
snapshots the complete repaired tree, including staged, unstaged and new files. Re-resolve the final policy at the
trusted bases with the entire repaired path set, capture coverage before re-review and check every newly
applicable provider, security, acceptance and integration obligation. Run affected required checks and independent
re-reviews. Keep the repair uncommitted when a required provider is unavailable, coverage changes or the same
failure persists; carry a newly demonstrated failure back through the bounded repair step. Only after checks and
independent review pass for the current inputs may the execution worker commit the repair, recheck its coverage
and continue closeout.
