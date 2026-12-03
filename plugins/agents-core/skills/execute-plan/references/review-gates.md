# Review gates and native repairs

Read this before the first review dispatch of a run (step 5.6) and before any repair (steps 5.7 and 7).

## Effective review decision

The execution worker resolves each gate in the actual code checkout and hub using
`at review-policy --from <claude|codex> --gate <gate> --code-repo <checkout> --code-rev <base> --hub-rev <base>`.
Include the changed paths and criteria. Keep each policy fingerprint and its sources. Honor
owner-written instructions in addition to the resolver. A required unavailable peer blocks before
dispatch. Use the same gate and trusted revisions on resume. A code-aware reviewer cannot satisfy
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
