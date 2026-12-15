## Status: DONE
## Verdict: PASS
Checked: forged, stale and foreign receipts, a state file the session controls, path tricks, failure paths. I found no blocking finding.

1. [M] (pre-existing) plan_receipt.py:56-58 — non-blocking. The receipt is a plain sha256 with no key, so any writer can forge it. Bypass: the coordinator tells a worker to mark every row committed and append `at run-guard plan-receipt` output, or to copy or symlink another run's closed state and plan. The Stop hook already accepted this before the diff and wrote DONE, which opened the tools. The diff only opens them earlier.
2. [M] (diff) coordinator-tools.sh:18-23 — non-blocking, an accepted race (plan P2). The fence opens while a background closeout worker may still run, so the coordinator gets Bash before the Stop hook's live-worker check (run-guard.sh:242).
3. [M] (diff) test-hooks.sh:1425 — non-blocking. Only Bash is tested; the plan asks for Bash and Write.

Passes:
- **Forged:** the coordinator cannot append the line itself. `>` is refused, `plan-receipt` only prints, and no allowed `at` verb writes `Verified:`.
- **Stale:** the hash covers the state file (all non-`Verified:` lines) and the plan's bytes. The last `Verified:` line is the one judged.
- **Foreign:** a re-arm only appends `state` lines, and every one must pass. An empty list or any `task` line keeps the fence.
- **Paths:** the path is stored absolute at arm time and read with `IFS= read -r`. A newline breaks marker_wellformed, which keeps the fence closed.

Report: docs/_plans/_runs/template-run-friction/phase-2/review-security.md