# Review gates and native repairs

Read this before the first review dispatch of a run (step 5.6) and before any repair (steps 5.7 and 7).

## Effective review decision

The execution worker resolves each gate in the actual code checkout and hub using
`at review-policy --from <claude|codex> --gate <gate> --code-repo <checkout> --code-rev <base> --hub-rev <base>`.
Include the changed paths and criteria. Keep each policy fingerprint and its sources. Honor
owner-written instructions in addition to the resolver. A required peer that is unavailable parks
that push (§"Final peer"). Use the same gate and trusted revisions on resume. A code-aware reviewer cannot satisfy
blind acceptance. Capture a `--prepare` token before review, then use `--record`, `--before`,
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
A fresh reservation (exit 0) authorizes one implementation dispatch. Exit 3 means the execution
worker retrieves the already completed repair report. Exit 4 means a prior reservation is
unresolved. Inspect the worktree and recover its worker reply, or return the checkpoint and the
decision needed. Changing the key, resuming, or increasing the run mode never authorizes a
replacement dispatch. Once the scoped worker actually finishes and its report is persisted, use
`at task objective finish <task-or-plan> --gate <gate> --key <repair-id> --report <worker-report>`.
This records the repair and its evidence. Independent review determines whether it passes.

## Size the phase review (step 5.6)

A report-producing reviewer is read-only and sized to the phase (`agents-core:subagent-protocol` §"Review round"):

- A **small phase** (one concern, under ~150 changed lines in `size.md`, nothing that calls the security audit)
  gets one `reviewer` `Stage: both` → `review.md`, in either mode; so does a phase whose diff touches only docs,
  plans or run files, whatever its size. A peer run joins only when `agents.peerRequired` is `true`.
- Any other phase, small mode: that reviewer and a second `reviewer` for tests and failure paths
  ([briefs.md](briefs.md) §"Second reviewer") → `review-2.md`. Both must pass.
- Any other phase, large mode: `reviewer` `Stage: spec` → `review-spec.md` and `Stage: quality` →
  `review-quality.md`.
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
takes the peer's place.
`at task run-state check <TASK-ID> --final` fails when phases are committed, `final-review-peer.md` is missing
and the `code_repo` checkout requires the peer.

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
