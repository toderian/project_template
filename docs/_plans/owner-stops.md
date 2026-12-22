# Plan: fewer owner stops in authorised runs

Status: revision 3, 2026-12-22. Owner approved the item list ("start the execution"). Architecture review round 1:
REVISE (reviewer) and BLOCKED (peer); round 2: REVISE (peer, composite 2.8). Every finding is dispositioned in
"Critique history".

Execution: parallel
Branch: `feat/owner-stops` (worktree; the live plugin checkout is not edited during the run)

Source: a review of six weeks of downstream sessions on one machine (Claude Code and Codex transcripts). The
evidence, with session ids and quotes, is kept outside the repository; briefs point at it.

## Why

Counts are from December sessions. They span installs from 1.19 to 1.37, so "Remaining gap" says what HEAD
`6b7dd61` (1.37.0) still does; only that column is in scope.

| # | Finding | Size | Remaining gap at HEAD |
|---|---|---|---|
| F1 | Run ends `Run: BLOCKED owner: push … open PRs` although the git rules allow the push | ~52 turns | run states default to `autonomy: L1` (`lib/task_run.py`, `agents-tasks` brief and repo defaults); `agents-core:git-discipline` says "A push needs both"; the guard accepts the BLOCKED |
| F2 | Run waits for the owner to type "merged" | ~48 turns | a closed-out run no longer waits (1.36); `at pr status` is still one-shot, so stacked work learns of a merge only when told |
| F3 | Owner asks "merged base? version bump? PR ready?" | 31 asks | the ship checklist (1.34) is checked, not run |
| F4 | Force-with-lease on the agent's own branch refused; owner runs it by hand | 3 | the exact run-owned lease passes only for `Stack:` branches, not the run's own `branch:`; the seed deny `Bash(git push --force*)` also matches `--force-with-lease` |
| F5 | Permission dialog in bypass mode | 17 | `allowProtectedPush` retired in 1.34; `at pr merge:*` and `at pr stack:*` can still sit in a repository's `ask` list |
| F6 | Downstream contract older than the seed, or contradicting it | 1 repo, all runs | `at doctor` compares routing only, not the "Autonomy and git" block |
| F7 | `block-dangerous-git.sh` false positives | 149 variable-as-command, 17 merge fence, 3 heredoc prose, piped grant reads | patterns still present |
| F8 | `coordinator-tools.sh` false positives | 36 of 74 | memory directory, own run directory, `date`, piped `at` |
| F9 | Run guard refusal loops | 228 refusals, 120 repeats | a five-refusal cap exists; a live background subagent is not an accepted `WAITING` id |
| F10 | Context limit ends as an owner block | 7 turns | strict context mode refuses the handoff note |
| F11 | Review gate or round cap reaches the owner | 41 stops; owner never chose "stop" | a moved base spends the push gate; a reply without verdict is counted; the default ceiling equals the cap |
| F12 | In-scope decision asked again after the owner ruled it | 111 asks, 86% took the recommendation | rulings are per task; free-form BLOCKED is accepted in a run without a grant |
| F13 | Shared lab resource or preview asked each time | 17 turns, 18 preview asks | leases are per command, with no service kind and no task on the holder |
| F14 | Codex asks mid-run | 33 asks | the question gate ships to Claude only |
| F15 | Read-only Codex reviewers cannot run tests | 74 reviews | no writable scratch settings |
| F16 | `at sup land` refuses on another session's untracked files; ids clash across branches | 6 + 1 | whole-tree dirty check; reservation reads one ref |
| F17 | Owner asks for status | 283 messages | downstream statusline copy predates the run row; `at task status` shows one repository |

## Decisions

- Decision: the git rules are the only push authority. An owner-started run pushes the branches the rules allow
  and opens the pull request. Protected branches and merges keep their rules. Recorded autonomy stays as a
  record of what the owner said; it no longer vetoes a push the rules allow.
- Decision: force-with-lease extends the existing run-owned stack lease to the run's own `branch:`. No new rule
  action, no network in the hook, deny when ownership is unknown.
- Decision: no agent-usable guard release and no second refusal counter. The existing five-refusal cap stays.
- Decision: no `WAITING merge`, no `WAITING limit-reset`, no headless restart on handoff (deferred).
- Decision: no new top-level commands. `at pr status --wait`, `at pr ready`, `at lease` service fields,
  `at task status --all`, `at ruling add|list`.
- Decision: `at update` keeps writing nothing in a repository. Adoption is `at init`; `at doctor` reports.
- Decision: one automatic review gate per task and gate kind, on a moved base only, default on
  (`auto_gates: 1`), `0` disables it. The automatic gate is exactly one more peer dispatch, counting retries and
  replies without a verdict — why: the owner extended every such gate by hand — cost if wrong: one extra peer
  dispatch per task and gate kind, six at most.
- Decision: a ruling needs the owner's quoted words and never covers release, deploy, data loss, credentials
  or a merge.
- Decision: no release in this plan. The run ends with the branch pushed and its pull request open.

## Scope

In: P1 to P8 below.
Out: release and version bump; edits in downstream repositories (see Owner actions).

## Deferred

- Fresh headless session on `Run: HANDOFF` (a live old session, inherited permissions and budget need a design).
- A wake source for a usage-limit reset.
- Arming the guard from a typed "go on".
- Supervisor queue noise.
- `at doctor` warnings for a missing ship list or missing resources file.

## Interfaces (fixed here so lanes can start at once)

| Name | Lane | Contract |
|---|---|---|
| `at pr status --wait S [--interval S]` | P4 | reuses the existing poll loop; writes `Merged:` to the run state once per PR; exit 0 all merged, today's pending code at the timeout, 3 with one line for closed-unmerged or a `gh` failure |
| `at pr ready --task <ID> [--dry-run] [--title T] [--body-file F]` | P4 | runs the repository's ship checklist: merge the base, run its `bump` command, `at check`, push through the push hook, create or un-draft the PR, print the links; a step already done is skipped on a rerun (a `bump` is done when its commit is on the branch and not yet on the remote); exit 3 with one line when a step fails; never merges; a worker runs it, not the coordinator |
| `Run: BLOCKED owner-only: <item> \| reply: <words or command>` | P3 | the accepted BLOCKED form in every armed run; `<item>` matches the tool items, the task's `Owner only:` items or a default class: `scope`, `acceptance`, `security`, `money`, `legal`, `data-loss`, `release`, `deploy`, `credentials`, `external` |
| `at ruling add --class C --quote Q [--task ID] TEXT`, `at ruling list [--class C]` | P6 | durable per-repository owner rulings; line `- <date> [<class>] <text> (from: <task|chat>) — owner: "<quote>"`; a later ruling of a class is listed last and wins |
| `at lease` service resources | P7 | `.agents/resources.json` entries of kind `service` (`port`, `serve`, `stop`, `health`, `url`) or `host` (`restore`); a hold records the task; takeover gains one reason: the holder's task is archived or closed; `bound` leases are never taken |
| `at task status --all` | P7 | one line per armed run on this machine: task, phase, row status, running job, `Needs you`, held leases |
| `auto_gates` in `.agents/review-policy.json` | P5 | default 1 |
| `preview:` line in the seed Commands slot | P8 | command, URL and resource names of the review preview |

## Phases

All lanes start at once. Shared files order merges, not starts, and
have one owner each: `lib/grants.py` owner-item list: P3; the rest of `grants.py`: P5; `hooks/coordinator-tools.sh`:
P2; `hooks/run-guard.sh`: P3; `lib/at.py`: each lane only its own subcommand, the integration worker resolves;
`CHANGELOG.md`: integration, from the lane reports. Merge order: P1, P2, P3, P5, P4, P6, P7, P8.

### P1 (F4, F7) — Git and shell hooks stop blocking safe commands

Files: `plugins/agents-core/hooks/block-dangerous-git.sh`, `plugins/agents-core/hooks/block-dangerous-bash.sh`,
`plugins/agents-core/hooks/tests/test-hooks.sh`

- [ ] A variable used as a command word is resolved from literal assignments in the same command, the value is
  substituted, and every fence runs on the result. An unresolved name denies where it denies today.
- [ ] The merge fence matches `/merge` only as a path segment of a `gh api` or HTTP call; a read-only `gh api`
  inside `$( )` passes.
- [ ] Grant-module import detection ignores heredoc and quoted prose; a heredoc fed to an interpreter still denies.
- [x] Grant reads that still deny (`at grant list`, a pipe to `head`, `tail` or `grep`) pass.
- [x] `git reset --hard` and `git clean` pass only when the working tree and the git common directory are both
  under the scratch or temp directory.
- [x] `--force-with-lease=<branch>:<full sha>` passes for the armed run's own `branch:` under the existing
  run-owned proof: the sha equals the local remote-tracking ref, the refspec targets the checked-out branch, the
  branch is not default, protected or integration, and the run state holds the tool-written line recorded when
  the run created the branch. A reflog entry is not proof. Deny test: a shared branch that existed before the run,
  with its commits fetched and checked out locally, also when the run state names it as `branch:`.
- [x] `block-dangerous-bash.sh`: the curl-pipe pattern does not match `\|` inside a quoted grep pattern; `&`
  followed by `wait` is not a detached process.
- [x] Deny tests: `a=g; b=h; $a$b`; `x=env; $x gh pr merge 1`; a resolved interpreter running guarded work; a
  linked worktree in temp; foreign commits under the lease; short sha; no armed run; a branch the run does not
  name; protected branch; bare `--force-with-lease`; `--force`; `-f`; `+refspec`.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`

### P2 (F8, F14, F15) — Coordinator and question gates

Files: `plugins/agents-core/hooks/coordinator-tools.sh`, `plugins/agents-core/hooks/hooks.json`,
`scripts/build.py`, `plugins/agents-core/lib/sup_guard.py`, `plugins/agents-core/lib/task_run.py`,
`plugins/agents-core/hooks/tests/test-hooks.sh`, `scripts/tests/test_codex_compat.py`

- [x] The coordinator may read and write its memory directory, read its own run directory, run `date`, and pipe
  an `at` command to `head`, `tail`, `grep` or `wc`.
- [x] The coordinator may not run `at pr ready`; `at pr status --wait` is allowed.
- [x] The question gate is carried by the generated Codex hooks for the Codex question tool; it is marked
  unverified until a live Codex event confirms the tool name. Actor checks stay Claude-only.
- [x] `sup-guard` allows `grep -E`, `tail` and `wc` on the supervisor's own tool results.
- [x] A read-only headless reviewer gets a per-run temp directory, `PYTHONDONTWRITEBYTECODE=1` and the pytest
  cache off; the repository stays read-only.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/build.py --check`; `python3 scripts/tests/test_codex_compat.py`

### P3 (F1, F9, F10, F12) — Run guard: one BLOCKED form, live waits, merge-only finish

Files: `plugins/agents-core/hooks/run-guard.sh`, `plugins/agents-core/hooks/lib/run-open.sh`,
`plugins/agents-core/hooks/context-guard.sh`, `plugins/agents-core/lib/grants.py` (owner-item list only),
`plugins/agents-core/hooks/tests/test-hooks.sh`

- [x] `Run: WAITING` is accepted for a live background subagent of this session; the cause of the repeated
  identical refusals is fixed inside the existing five-refusal cap.
- [x] The owner-item list has one source for the guard and `grants.py`. It keeps today's items and gains the
  default classes. An armed run without a grant gets the strict check: free-form `Run: BLOCKED owner: <text>` is
  sent back with the list.
- [x] At level `decide` or `full`, `new gate` is not an accepted BLOCKED item, and `review cap` is accepted only
  when the run state holds `Note: review cap reached: <kind> (…)`, which P5 writes when it refuses another gate.
  Both outcomes are tested. P3 also owns the shared-default assertion (`test-at.sh`) and the supervisor reader
  (`sup_ask.py`).
- [x] A BLOCKED without `| reply:` is sent back once asking for it.
- [x] A BLOCKED that names a push or a PR the git rules allow is sent back with the push command.
- [x] A run with every row committed and closeout's `Awaiting merge:` line ends, also when no `Merge pending:`
  line exists. Deny test: rows committed, PR open, no closeout line.
- [x] Strict context mode lets the handoff note and the state commit through; the stop message gives the owner
  the exact resume command.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`

### P4 (F2, F3) — Pull requests: ready and wait

Files: `plugins/agents-core/lib/pr_merge.py`, `plugins/agents-core/lib/check.py`, `plugins/agents-core/lib/at.py`
(pr subcommand only), `scripts/tests/test-at.sh`, a new `scripts/tests/test_pr_flow.py`

- [x] `at pr status --wait` and `at pr ready` as in Interfaces, tested against a stubbed `gh`, built on the 1.34
  ship checklist.
- [x] The push of `at pr ready` goes through `block-dangerous-git.sh`; deny tests for a missing review stamp, a
  missing check stamp and a branch the rules ask about.
- [x] Defined and tested: no PR recorded, closed without merge, unknown `gh` state, a second run after a partial
  one, `--dry-run` with no effect.
- [x] An unknown ship step or key is an error.

Checks: `python3 scripts/tests/test_pr_flow.py`; `bash scripts/tests/test-at.sh`

### P5 (F11) — Review gates inside the grant

Files: `plugins/agents-core/lib/peer.py`, `plugins/agents-core/lib/review_policy.py`,
`plugins/agents-core/lib/task_objective.py`, `scripts/tests/test_review_policy.py`, `scripts/tests/test-at.sh`

- [x] One automatic gate per task and gate kind on a moved base, as in Decisions; the new gate's brief carries
  the open findings. Deny tests: `strict`, exhausted, `auto_gates: 0`, same base, unavailable peer, and a second
  request after the one dispatch returned no verdict. A refusal writes `Note: review cap reached: <kind> (<auto
  gate used|auto gates off>)` to the run state once.
- [x] A saved reply without a verdict is forgiven twice per gate row and the third counts;
  its reason is classified `credits`, `policy`, `login` or
  `timeout`, and `credits` and `policy` are reported at once.
- [x] The default repair ceiling is the cap plus two; a round past the cap runs only while the blocking count
  reached a new minimum within the last two rounds. A policy file's `repair_ceiling` wins.
- [x] The implementer cap reads the phase allowance.

Checks: `python3 scripts/tests/test_review_policy.py`; `bash scripts/tests/test-at.sh`

### P6 (F5, F6, F12, F17) — Rulings, settings adoption, contract drift

Files: `plugins/agents-core/lib/at.py` (ruling, init, doctor), a rulings module or the existing store it
extends, `plugins/agents-core/seed/settings.json`, `scripts/tests/test-at.sh`, a new `scripts/tests/test_rulings.py`

- [x] `at ruling add|list` as in Interfaces; `add` refuses a missing quote and the five excluded classes.
- [x] `at init` removes an `ask` rule only when an earlier seed shipped that exact string in `ask`, and replaces
  the retired force-push deny with forms that do not match `--force-with-lease`. An owner-written rule survives.
- [x] `at doctor` warns for an `ask` rule the seed has in `allow`, for each seed bullet of "Autonomy and git"
  missing downstream (with the text), for each contradicting line (with file:line), and for a statusline that is
  an older template copy. It writes nothing.

Checks: `python3 scripts/tests/test_rulings.py`; `bash scripts/tests/test-at.sh`

### P7 (F13, F16, F17) — Service leases, status, landing

Files: `plugins/agents-core/lib/lease.py`, `plugins/agents-core/lib/task_report.py`, `plugins/agents-core/lib/at.py`
(lease, task status), `plugins/agents-core/lib/sup.py`, `plugins/agents-core/lib/sup_watch.py`,
`plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh`, a seed resources example,
`scripts/tests/test_lease.py`, `scripts/tests/test-at.sh`

- [x] Service and host resources as in Interfaces, on the existing take, release and list; the failed-restore
  and live-holder protections stay; a PID is stopped only when its command line matches the record.
- [x] `at task status --all` as in Interfaces.
- [x] `at sup land` no longer refuses for untracked files outside the paths the landing changes. A staged or
  modified tracked file still refuses. Tests: unrelated untracked files survive a successful and a failed landing.
- [x] The id reservation also reads ids on every local and remote-tracking ref.

Checks: `python3 scripts/tests/test_lease.py`; `bash scripts/tests/test-at.sh`

### P8 (F1, F3, F6, F11, F12, F13) — Contract and skills say the same thing

After: P1 to P7 (merge order only)

Files: `plugins/agents-core/seed/AGENTS.md`, `plugins/agents-core/skills/git-discipline/`,
`plugins/agents-core/skills/unattended-run/`, `plugins/agents-core/skills/execute-plan/`,
`plugins/agents-core/skills/ask/`, `plugins/agents-core/skills/subagent-protocol/`,
`plugins/agents-core/skills/setup-project/`, `plugins/agents-tasks/skills/complete-task/`,
`plugins/agents-tasks/skills/task-ledger/` (autonomy default text), the `agents-tasks` seed repo defaults, `README.md`

- [x] The seed and `agents-core:git-discipline` say: the git rules decide a push; an owner-started run pushes
  and opens the PR where they allow it. "A push needs both" is gone, and no default text tells an owner-started
  run to stay local.
- [x] `agents-core:execute-plan` runs `at pr ready` through a worker before "ready", uses `at pr status --wait`
  for stacked work, serves the `preview:` under a lease when the seed declares one, and ends a context limit
  with `Run: HANDOFF`, never as an owner block.
- [x] `agents-core:unattended-run` has a default decision table and an owner-only list equal to the guard's.
- [x] `agents-core:ask` reads `at ruling list` before a question, records a standing owner answer with
  `at ruling add`, and adds a `Findings:` line.
- [x] `agents-core:setup-project` adoption inserts the seed bullets `at doctor` lists and raises contradicting
  lines once.
- [x] Every `SKILL.md` stays under 500 lines; skills are named by full id.

Checks: `python3 scripts/build.py --check`; `python3 scripts/tests/test_skill_commands.py`

## Done when

- Every phase box is ticked, `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh` pass on the
  integrated branch, and the final review has no blocking finding.
  Not met in full: three P1 boxes stay unticked, with the replay criterion below; the rest holds.
- The recorded false positives pass the P1 and P2 hooks, and the recorded correct denials still deny.
  Not met: 4 of 175 git rows and 2 of 11 shell rows pass; the relaxations that an audit broke went back to the base rule (state.md, Ruling: P1).
- The branch is pushed and its pull request is open.
  Not yet at this commit: the push and the pull request follow it.

## Owner actions

- Merge the pull request; release when wanted.
- In each downstream repository after the release: `at init`, then `at doctor`; adopt what it lists.

## Risks and unknowns

- P1 and P3 change guards. Each change has a deny test; the security review covers both.
- The Codex question tool name is unverified on a live session.
- A moved base opens one more peer run per task and gate kind.
- A ruling's quote is typed by the agent; it is committed and visible in review.

## Critique history

Round 1, 2026-12-22. Reviewer: REVISE (composite 2.0). Peer: BLOCKED (composite 1.8). Reports:
`_runs/owner-stops/architecture-review.md`, `architecture-review-peer.md`.

| Finding | Disposition |
|---|---|
| Merge-only rule skips final review | accepted: closeout's `Awaiting merge:` line is required (P3) |
| Guard release disarms the merge fence; refusal counter duplicates the cap | accepted: both dropped |
| New BLOCKED class list drops accepted stops | accepted: one list, today's items kept, one owner (P3) |
| `at pr ready` bypasses the push gates | accepted: push goes through the hook; refused for the coordinator |
| `at pr wait` writes where nothing reads; `WAITING merge` contradicts the contract | accepted: `at pr status --wait`, run state |
| `force-own` does not define "own"; a new rule action breaks older plugins | accepted: existing run-owned proof, reflog check, no new action |
| A ruling lets an agent authorise itself | accepted: quote required, five classes excluded, no `match` |
| `at update` would rewrite repositories | accepted: `at init` adopts, `at doctor` reports |
| Variable resolution by allow-list is bypassable | accepted: substitute, then every fence |
| Scratch reset in a linked worktree | accepted: common directory check |
| Three automatic gates renew quota on churn; wants committed opt-in | narrowed: one gate, moved base only, policy key; default on stays (see Decisions) |
| Handoff restart can duplicate a live worker | accepted: deferred |
| Removing an owner-written `ask` rule | accepted: seed history decides; otherwise a warning |
| Landing can capture unrelated edits | accepted: only untracked non-overlapping files are relaxed |
| Counts span stale installs | accepted: "Remaining gap" column |
| New commands duplicate `at lease`, `at task status`, `at pr merge` | accepted: folded |
| Mandatory doctor warnings, colloquium trigger | accepted: dropped |
| Split P3, P6, P7 | not split: each lost about half its scope; one diff each |
| Serialize P8 after contracts settle | accepted: P8 starts on this revision |

Round 2, 2026-12-22. Peer: REVISE (composite 2.8, +1.0). Report: `_runs/owner-stops/architecture-review-peer-2.md`.

| Finding | Disposition |
|---|---|
| Reflog membership is not branch ownership | accepted: tool-written creation line or the stack-only exception; deny test for a shared branch (P1) |
| Automatic gate: a fresh gate allows three counted runs; verdictless attempts unbounded | accepted: one dispatch per task and gate kind, retries counted; default on stays (P5) |
| An identical owner-typed settings string cannot be told from the seed's | narrowed: the seed's force-push deny is replaced by a deny that still refuses force and allows `--force-with-lease`, and `at init` prints the replacement; owner-typed `ask` rules are kept and reported (P6). Decision: a kept deny would leave every seeded repository refusing the lease push, which is the stop this plan removes |
| Landing relaxation, reservation with unwritable shared state | accepted: landing checkout only; three tests; allocation refused (P7) |
| `review cap` rejected even when another gate is refused | accepted: accepted once the refusal line exists (P3, P5) |
| `at pr ready` retry after a bump | accepted: observable bump completion; retry test after a failed push (P4) |
| Guard coverage: shared-default assertion, supervisor reader, memory path | accepted: P3 owns both; P2 denies a path resolving outside the memory directory |
