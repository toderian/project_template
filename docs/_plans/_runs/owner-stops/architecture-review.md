## Status: DONE_WITH_CONCERNS
Report: <integration checkout>/docs/_plans/_runs/owner-stops/architecture-review.md

## Verdict: REVISE

Round 1. I used Read, Grep and Glob only and ran no tests. The plan's replay counts are unverified. Paths are relative to `<integration checkout>/plugins/agents-core/`.

| Axis | Score | Delta | Evidence |
|---|---|---|---|
| Assumption audit | 2 | — | Most causes hold; B5, B6, B8 and the Codex question tool do not |
| Scope creep | 3 | — | Items trace to findings, except `at pr note` |
| Existing solutions | 1 | — | No search cited; three commands rebuild existing code |
| Minimalism | 2 | — | Seven new commands; P3, P6 and P7 are bundles |
| Uncertainty | 2 | — | Several contracts undefined |
| **Composite** | **2.0** | — | One axis at 1: REVISE |

P1 is running: send it B6 and N1 now.

## Blocking findings (required changes)

**B1. The merge-only rule skips final review (P3).** "Every phase committed and PR open" removes the hold for final validation, review and closeout (`hooks/lib/run-open.sh:61-66`).
Edit: still require closeout's `Awaiting merge:` line. Deny test: rows committed, PR open, no closeout.

**B2. `at run-guard release` disarms the merge fence (P3).** The raw-merge fence needs an active marker (`run-open.sh:126-130`, `hooks/block-dangerous-git.sh:683`). The coordinator hook refuses only `disarm` (`hooks/coordinator-tools.sh:92-95`). If `.ctx` counts as the handoff marker, release opens whenever context is over budget (`context-guard.sh:93-95`).
Edit: drop it; BLOCKED owner-only and HANDOFF already exist. Otherwise it only permits the stop, keeps marker and fences, and ignores `.ctx`. Deny test: raw merge after release.

**B3. The BLOCKED class list drops accepted stops (P3, P5).** It omits `review cap`, `new gate`, `provider login`, `peer disable`, `token budget` (`lib/grants.py:516`, `hooks/run-guard.sh:590-594`) and the task's `Owner only:` items (`run-guard.sh:390-402`).
Edit: extend the `grants.py` matcher as one shared constant, keep both sets, and name one owning lane.

**B4. `at pr ready` bypasses the push gates (P4).** Hooks never see a push from a Python subprocess, so the review stamp, check stamp and push policy are skipped.
Edit: pipe the push through `block-dangerous-git.sh`, as `cmd_stack` does (`lib/pr_merge.py:474-483`). Refuse it for coordinators, like `at check` (`coordinator-tools.sh:110-111`). Deny tests: each stamp missing.

**B5. `at pr wait` writes where nothing reads (P3, P4).** Readers take `Merged:` from state.md, not the execution log (`run-open.sh:33-40`, `pr_merge.py:103-119`). Status covers only `Merge pending:` lines (`pr_merge.py:417-419`). `WAITING merge` contradicts "a merge is never a stop" (`run-guard.sh:11`), and a detached job does not wake Claude (`run-guard.sh:437-449`).
Edit: drop `WAITING merge`. Add `at pr status --wait S`, reusing the existing poll loop (`pr_merge.py:317-325`), writing state.md, exits 0/3/1. Define closed-unmerged, `gh` failure and timeout.

**B6. `force-own` does not define "own" (P1).** An agent can fetch a colleague's tip, satisfy the lease and overwrite their commits. The merged-PR check needs network, but this reader is "no network" (`lib/git_rules.py:10`). Unknown actions make the rules file broken, so sessions on an older plugin deny every push and merge (`git_rules.py:23,36-40,61-63`).
Edit: allow only this run's `branch:` or `Stack:` branches, never default, integration or protected ones. Add no new action to the rules file. Fail closed. Deny tests: foreign commits, short sha, merged PR, `gh` failure.

**B7. `at ruling` lets an agent authorise itself (P5).** `--quote` is optional, the agent runs `add`, and `match` has no algorithm.
Edit: an unquoted entry is a `Decision:` and never authorises. Release, deploy, data loss, credentials and merge are never covered. Replace `match` with `list`; fix the line format.

**B8. `at update` would rewrite repositories (P6).** `cmd_update` touches none today (`lib/at.py:1561-1669`). `AGENTS.md` is owner-owned (`seed/AGENTS.md:3-4`), and conflicts mean "Stop and ask" (`skills/setup-project/references/adopting-updates.md:50,63`).
Edit: settings changes go in `at init`; doctor reports drift; `agents-core:setup-project` adopts it.

## Non-blocking findings

**N1. Narrow the other loosenings.**
- **Variable commands (P1):** denying only values that resolve to `git`, `gh`, `curl` or `at grant` passes `x=env; $x gh pr merge 1`. Substitute, then run every fence. Deny unresolved names only beside a merge word; `"$VIRTUAL_ENV/bin/python"` passes today.
- **Scratch `reset --hard` (P1):** a linked worktree in temp shares the real repository. Require the git common dir under scratch too.
- **Automatic gates (P5):** every fix changes the content hash (`lib/peer.py:271-276`), so three gates allow up to 12 runs. Allow one, only when the base diff changed or blockers fell.
- **Lease takeover (P7):** keep overdue and idle together (`lib/lease.py:206-215`); never take a `bound` lease.
- **Handoff restart (P3):** the old session may still be writing. Require it dead, apply `authorise()` (`lib/run_watch.py:300-329`), and count restarts in the same record.
- **Stale ask rules (P6):** safe as exact-string removal. Test that a repository's own rule survives.

**N2. Correct these Cause cells.**
- F1: L1 also comes from `lib/task_run.py:1135`, and in agents-tasks from `task_brief.py:686`, `repos-and-autonomy.md:49` and `seed/.config/repos.project.md:17`. Add them to P8.
- F2: a pending merge already does not hold a closed-out run.
- F5: `allowProtectedPush` was retired in 1.34 (`at.py:367-372`). Two `ask` strings remain for `RETIRED_RULES`.
- F7: `at grant show`, `check` and `--help` already pass (`block-dangerous-git.sh:557-559`).
- F8: task output files are already readable (`coordinator-tools.sh:160-164`).
- F9: a five-refusal cap exists (`run-guard.sh:58,524`). Drop the second counter.
- F11: runs with no saved reply are already uncounted (`peer.py:716-727`). Only replies without a verdict remain.
- F13: `at lease` already has a queue, restore and takeover.
- F17: `at task status` already lists open runs (`lib/task_report.py:756`).

**N3. Reuse instead of adding.** Drop `at pr note`: `at pr merge` already records and notifies (`pr_merge.py:390-407`). Fold `at lab` into `at lease` and `at status` into `at task status --all`. `at pr ready` should call `at check`.

**N4. Lanes.** `grants.py` (P1, P3, P5), the `at.py` doctor (P4, P6, P7), `run-guard.sh` text (P3, P5) and `coordinator-tools.sh` (P2 plus every new command) need one owner each. Both large test files are append-mostly. The last merge reruns `build.py`.

**N5. Split.** P3: watcher restart apart from Stop-hook changes. P6: rulings apart from settings drift. P7: landing and id reservation apart from leases.

**N6. An implementer would have to guess:**
- The `ship` list format, what `bump` runs, and the PR base, title and body. `check.py:82-130` silently ignores unknown keys.
- `limit-reset`: evidence, who wakes the session, and a passed reset time.
- How a Codex reviewer gets a scratch root while the repository stays read-only (`task_run.py:489-491` uses `read-only`).
- The Codex question tool's name, and whether PreToolUse fires for it. Core has no reference; probe first.
- Whether id reservation fails loudly in sandboxes, where today's fallback is deliberate (`reserve_work_item.sh:210-211`).
- `preview:` syntax and how an "older template copy" is recognised.
