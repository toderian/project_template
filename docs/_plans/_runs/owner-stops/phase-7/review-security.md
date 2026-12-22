## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01, A02, A05, A06, A08, A09, A10, secrets, ASI02, ASI05, ASI07, LLM01. A03, A04 and A07 do not apply.
Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-7/review-security.md

Static review; nothing was run. Paths are under `<p7 lane>/plugins/agents-core/`, except finding 8.

## Findings

1. [C] (diff) lib/sup.py:299 — **High, A08.** A failed landing overwrites other sessions' newer work.
   - Input: session B appends to an untracked hub file while A's landing runs a slow pre-commit hook, and the hook then fails.
   - Effect: the handler writes the pre-merge snapshot over B's edits, silently. It recreates files B deleted. `write_bytes` follows an untracked symlink, so it can roll back a file outside the repository. A write by B during the ledger sync also triggers this (line 282).
   - Fix: remove the write-back. `reset --hard` leaves these files alone, and overlapping paths are already refused. Restore only what the ledger sync itself wrote, never through symlinks.

2. [I] (diff) lib/lease.py:396 — **Medium, A01/A06.** `release` races with takeover.
   - Input: A archives its task, then releases with a 30 s `restore`. B, waiting with `--wait`, sees the closed task and takes over.
   - Effect: A then deletes B's record (399), so a third session gets a held service. If A's cleanup fails, line 442 replaces B's hold with "owed", and the next taker stops B's server. Lines 360, 467 and 474 also write or unlink without checking.
   - Fix: give each record a unique token and compare it under the lock before every write or unlink. Mark the record "releasing" during cleanup.

3. [I] (diff) lib/lease.py:434 — **Medium, A01.** Resource names are host-wide, but cleanup runs the commands of the caller's repository.
   - Input: repositories A and B both declare `preview` (the seed example's name). A's task closes; B, which has a `stop`, takes over.
   - Effect: B's `stop` runs, A's process is never signalled, and line 358 drops its record. `release` from the wrong repository has the same fault.
   - Fix: record the declaring root and refuse on mismatch. After `stop`, end the recorded process if it still runs.

4. [I] (diff) lib/lease.py:413 — **Medium, A10.** `end_served` returns success when it cannot prove the server stopped.
   - Input: a host without `/proc`, or a `serve` whose shell exited while its children run.
   - Effect: the lease is freed with the old server running, and no message.
   - Fix: return failure (owed) without `/proc`, or while the process group still exists.

5. [I] (diff) lib/lease.py:877 — **Medium, ASI02/ASI05.** The listing command `at lease resources` now runs `health` through `sh -c`.
   - Input: a pull request adds `"health": "<any command>"`; an agent lists resources in that checkout.
   - Effect: the command runs with the agent's environment. `hooks/coordinator-tools.sh:92` allows this and `take --serve`, though it blocks `at check` for running checkout commands.
   - Fix: probe only with an explicit `--health`, and fence both forms for coordinators.

6. [I] (diff) lib/sup.py:127 — **Medium, A10.** `landing_leaves` ignores the exit code of `git status`.
   - Effect: a failed status reads as clean, and a later `reset --hard` can discard tracked edits. The old `is_dirty` raised.
   - Fix: use `git_out`.

7. [M] (diff) lib/lease.py:418 — **Low.** A forged record can kill any process of the same user, because `/proc` exposes start time and argv. With pid 1, `killpg(1)` becomes `kill(-1)`, which signals every process the user owns. No privilege is gained. Fix: require pid > 1 and `getpgid(pid) == pid`.

8. [M] (diff) plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh:148 — **Low.** A pushed branch holding `AUTH-9223372036854775807-F_x.md` overflows the counter and yields a negative ID. A large valid number persists in the high-water mark. Fix: cap the digits.

9. [M] (diff) lib/lease.py:147 — **Low.** `url` is printed raw, so terminal escapes pass. Fix: use `printable`.

10. [M] (diff) lib/lease.py:462 — **Low.** `serve.log` is created with the default umask and may hold server secrets. Fix: mode 0600.

11. [M] (diff) lib/lease.py:104 — **Low.** A malformed `served` value raises and breaks `at lease list`. Fix: validate it in `read`.

## Tests at risk
None deleted. The unwritable-state test now expects refusal, which is stricter.

## Passes
- **Processes:** pid, start time and argv must all match before a signal, so ordinary pid reuse is safe.
- **Shell:** no lease-record value reaches one.
- **Takeover:** `bound` holds are never taken over. Another repository cannot shorten a holder's TTL.
- **Paths:** resource names and task IDs are validated against traversal and globs.
- **`status --all`:** output passes through `printable`.
- **Reservation:** only object names are used, quoted; ref names never are.
- **Landing:** files already untracked at the start are never staged.
- **Secrets:** none found in the diff.

## Remaining risk
- Any same-user session can forge closure by creating an uncommitted `_todos_archived/<ID>-x.md` in the holder's checkout.
- `status --all` shows other repositories' question text to the agent; treat it as untrusted.

## Summary: FAIL on finding 1; findings 2 to 6 should be fixed in the same round.
