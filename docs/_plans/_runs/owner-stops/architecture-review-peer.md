Peer: codex (model gpt-6.2-astra, effort high), role plan-critic, 2026-12-22T13:47:34

## Status: BLOCKED
## Verdict: BLOCKED

### Scores

| Axis | Score | Delta | Evidence |
|---|---:|---|---|
| Assumption audit | 1 | — | December counts span stale installations. Version 1.37.0 fixed installations still running 1.19–1.32. `CHANGELOG.md:7` |
| Scope creep | 2 | — | Mandatory ship configuration and a colloquium after three rounds exceed the measured checklist and review findings. `owner-stops.md:140,210` |
| Existing solutions | 2 | — | Source search found merge recording, lease restoration and cross-session status. `pr_merge.py:410`, `lease.py:218`, `task_report.py:756` |
| Minimalism | 2 | — | P7 combines service lifecycle, status, landing and ID allocation. Its fence gives no deletion target or line ceiling. `owner-stops.md:179` |
| Uncertainty | 2 | — | Three automatic gates bound quota. No criterion proves branch ownership or preserves another writer’s index. `owner-stops.md:39,150,187` |
| **Composite** | **1.8** | **—** | **Below 2.0.** |

### Issues found (BLOCKED)

**Blocking findings**

- **F4/F7 — Git and shell guards.** A pinned SHA still permits overwriting another contributor’s unprotected branch. HEAD already permits an exact, run-owned stack lease. Keep that ownership proof, require explicit authority for expansion, and deny unknown ownership or PR state. P1 retains old force and concatenation denials, but specifies none for a shared branch or a resolved interpreter executing guarded work. Limit resolution to proven read-only invocations. Preserve executable-heredoc checks. `block-dangerous-git.sh:334,504,632`, `test-hooks.sh:2500,2569`.
- **F9/F10 — Release and restart.** Three repeated refusals or a stale handoff marker can abandon runnable work. Neither has a targeted deny criterion. Reuse `unblocked_work` and merge-only evidence. Reject release with runnable rows, unreadable state or another session’s marker. Claude already validates live waits and bounds refusals. Handoff restart could duplicate a live worker or inherit bypass permissions. Preserve authorization and budget checks across sessions, require single consumption, and retain supervised/bypass denials for the fresh-session path. `run-open.sh:42,91`, `run-guard.sh:437,524`, `run_watch.py:300,476`, `test_run_watch.py:197,297`.
- **F11 — Review authority.** Owner-started runs default to `decide`. Using that alone makes content churn sufficient to renew quota despite an explicit ceiling. No deny criterion covers this. Require committed opt-in, preserve findings across gates, and test strict, exhausted and unavailable-peer cases. No saved reply already costs zero runs. `grants.py:492`, `review_policy.py:124`, `CHANGELOG.md:90,135`.
- **F5/F6 — Settings ownership.** Removing an identical owner-authored `ask` silently removes confirmation. Existing tests preserve a *different* custom rule, leaving this case uncovered. Keep ambiguous entries and report them. `allowProtectedPush` retirement already shipped. Drift checks cover routing only. Keep adoption in repository-scoped init/setup. `test-at.sh:226`, `CHANGELOG.md:123`, `at.py:676,1600`.
- **F16 — Landing can capture unrelated edits.** Squash stages tracked changes with `git add -u`, commits the index, and later removes the worker tree. Keep clean-index and worker-cleanliness requirements until tests prove unrelated staged, unstaged and untracked files survive success and failure. Reservation already shares a locked high-water mark. Target its unwritable-state fallback and pre-existing IDs. `sup.py:248,265,477`, `reserve_work_item.sh:152`.

**Non-blocking findings**

- **F1/F2/F3.** L1 is a default, not universal (`task_brief.py:686`, this run’s `state.md:10`). Distinguish recorded autonomy from push authority. Extend `pr status` with bounded waiting and reuse pending/merged records for `pr note`. Hub readiness already polls. Define empty, closed and unknown PR outcomes, retry after partial `ready`, and dry-run effects. Reuse the enforced optional ship checklist and `at check`. `pr_merge.py:317,399,410,417`, `CHANGELOG.md:125`.
- **F8/F14/F15.** Coordinator already reads external task outputs. Codex intentionally omits its actor-dependent hook. Isolate the question check and verify a real Codex event. Demonstrate one affected test passing with scratch writable and repository writes denied. `coordinator-tools.sh:157`, `scripts/build.py:77`, `task_run.py:489`.
- **F12/F13/F17.** Reuse recorded rulings and supervisor instructions. Require owner provenance and conflict handling before cross-task reuse. Extend lease take/release/list with service fields, retaining failed-restore and live-holder protections. Extend `task status` across repositories. Current statusline already reads the run row. `ask/SKILL.md:26`, `sup_state.py:556`, `lease.py:206,282,312`, `task_report.py:769`, `seed/statusline.sh:131`.

### Required changes

1. Reclassify F1–F17 by installed version and remaining gap. Require a HEAD replay before each guard change. Define release refusal codes, reset timezone and wakeup source, and ruling/resource record formats. `owner-stops.md:58–68`.
2. Split P7. Assign one integration owner for `at.py` and `test-at.sh` across P3–P7. P4/P7 doctor changes exceed their command fences, and P5 lacks the implementer-cap caller. Serialize P8 after contracts settle. Drop mandatory doctor warnings and the colloquium trigger. Give each phase a deletion target and rough line ceiling. `owner-stops.md:72,135,157,181,196`.
