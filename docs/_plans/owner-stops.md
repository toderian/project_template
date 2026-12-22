# Plan: fewer owner stops in authorised runs

Status: draft 2026-12-22, owner-approved item list ("start the execution"); architecture review pending.

Execution: parallel
Branch: `feat/owner-stops` (worktree; the live plugin checkout is not edited during the run)

Source: a review of six weeks of downstream sessions on one machine (Claude Code and Codex transcripts). The
evidence, with session ids and quotes, is kept outside the repository; briefs point at it.

## Why

Measured in the downstream sessions, December only unless noted:

| # | Finding | Size | Cause at HEAD 6b7dd61 |
|---|---|---|---|
| F1 | Run ends `Run: BLOCKED owner: push … open PRs` although the git rules allow the push | ~52 turns | every run is recorded `autonomy: L1`; `git-discipline/SKILL.md` "A push needs both"; `seed/AGENTS.md` L1 default |
| F2 | Run waits for the owner to type "merged" | ~48 turns | `at pr status` is one-shot; nothing polls |
| F3 | Owner asks "merged base into branch? version bump? PR ready?" | 31 asks | ship checklist is prose in a seed comment |
| F4 | Force-with-lease on the agent's own branch refused; owner runs it by hand | 3 | `block-dangerous-git.sh` refuses every force form; seed deny `Bash(git push --force*)` |
| F5 | Permission dialog in bypass mode | 17 | stale `ask` rules stay in a downstream `settings.json` (`at pr merge:*`, `at pr stack:*`, `allowProtectedPush`) |
| F6 | Downstream contract older than the seed, or contradicting it | 1 repo, all runs | nothing compares the downstream "Autonomy and git" block with the seed |
| F7 | `block-dangerous-git.sh` false positives | 149 variable-as-command, 17 merge fence, 3 heredoc import, ~10 grant reads | patterns at `:506`, `:557`, `:622-654` |
| F8 | `coordinator-tools.sh` false positives | 36 of 74 | allow-list too narrow |
| F9 | Run guard refusal loops; owner types `at run-guard disarm` | 228 refusals, 3 disarms | no agent-usable release; identical refusals repeat |
| F10 | Context or usage limit ends as an owner block | 7 turns | no restart; limit is not a `WAITING` kind |
| F11 | Review gate or round cap reaches the owner | 41 stops, ~54 h idle; owner never chose "stop" | `peer.py` gate cap, `review_policy.py` cap 2 = ceiling |
| F12 | In-scope decision asked again after the owner ruled it | 111 asks, 86% took the recommended option | rulings live in chat only |
| F13 | Shared lab resource or preview asked each time | 17 blocked turns, 18 preview asks | "a shared environment" is owner-only; no service lease; no preview slot |
| F14 | Codex asks mid-run | 33 asks | the question gate is Claude-only (`scripts/build.py` drops it) |
| F15 | Read-only Codex reviewers cannot run tests | 74 reviews | no writable scratch root |
| F16 | `at sup land` refuses on another session's files; inbox ids clash across branches | 6 + 1 | whole-tree dirty check; reserve scans one ref |
| F17 | Owner asks for status | 283 messages | downstream statusline predates the run row; no cross-session status |

## Decisions

- Decision: the git rules are the only push authority. An owner-started run pushes the branches the rules allow
  and opens the pull request. Protected branches and merges keep their rules.
- Decision: `--force-with-lease=<branch>:<sha>` to a branch the rules allow, not protected, with no merged pull
  request, passes the hook (git rule action `force-own`, default `allow`). Every other force form stays refused.
- Decision: no new standing grant. `at grant rule` is already durable; with the first decision it is enough.
- Decision: `at run-guard release` is the agent's; `at run-guard disarm` stays the owner's.
- Decision: rulings live in `.agents/rulings.md` (committed), so `agents-core` needs no other plugin.
- Decision: no release in this plan. The run ends with the branch pushed and its pull request open.
- Decision: P1 and P2 start before the architecture review returns (evidence-based pattern fixes); P3 to P8 start
  after it.

## Scope

In: P1 to P8 below.
Out: release and version bump; changes in downstream repositories (see Owner actions); the supervisor queue
noise; arming the guard from a typed "go on" (a prompt hook that guesses intent).

## Interfaces (fixed here so lanes can start at once)

| Name | Lane | Contract |
|---|---|---|
| `at pr wait --task <ID> [--timeout S]` | P4 | polls every PR recorded for the task; writes `Merged: <url>` to the execution log; exit 0 when all merged, 4 on timeout |
| `at pr ready --task <ID> [--dry-run]` | P4 | runs the code repo's `ship` list from `.agents/checks.json` (`merge-base`, `bump`, `check`, `push`, `pr`), prints the PR links; exit 3 with one line when a step fails |
| `at pr note <PR-URL> --task <ID>` | P4 | records `Merge pending:` and `Awaiting merge:` without attempting a merge |
| `Run: WAITING merge <urls>` | P3 | accepted when `at pr wait` runs as a job for the task; no owner notice beyond the first |
| `Run: WAITING limit-reset <HH:MM>` | P3 | accepted on a usage limit; no owner notice |
| `Run: BLOCKED owner-only: <class>: <item> \| reply: <words or command>` | P3 | the only accepted BLOCKED form in an armed run; `<class>` is one of `scope`, `acceptance`, `security`, `money`, `legal`, `data-loss`, `release`, `deploy`, `credentials`, `external` |
| `at run-guard release --reason TEXT` | P3 | allowed when every open row is parked or blocked on an owner-only item, or awaits a merge, or a handoff marker exists; logged; owner notified once |
| `at ruling add --class C [--quote Q] TEXT`, `at ruling list`, `at ruling match TEXT` | P6 | append-only `.agents/rulings.md`; `match` exits 0 and prints the ruling, 1 when none |
| `at lab claim <resource> --task <ID>`, `at lab release <resource>`, `at lab status` | P7 | service resources declared in `.agents/resources.json` (`port`, `serve`, `stop`, `health`, `url`); the lease stores task and PID; a claim takes over when the holder's task is archived, its session is gone or the lease is overdue, and runs `stop` first |
| `at status` | P7 | one line per armed run on this machine: task, phase, row status, running job, `Needs you`, leases |
| `preview:` line in the seed Commands slot | P7, P8 | command, URL and resources of the review preview |

## Phases

Waves: 1: P1, P2; 2: P3, P4, P5, P6, P7, P8 (start at once after the architecture review). P8 merges last.
Shared files order merges, not starts: `lib/at.py` (P3, P4, P6, P7), `hooks/tests/test-hooks.sh` (P1, P2, P3),
`lib/grants.py` (P5 only), `CHANGELOG.md` (P8 only; other lanes put their entry in the lane report).

### P1 (F4, F7) — Git and shell hooks stop blocking safe commands

Files: `plugins/agents-core/hooks/block-dangerous-git.sh`, `plugins/agents-core/hooks/block-dangerous-bash.sh`,
`plugins/agents-core/lib/git_rules.py`, `plugins/agents-core/hooks/tests/test-hooks.sh`, `scripts/tests/test_git_rules.py`

- [ ] A variable used as a command word is resolved from literal assignments in the same command; the hook
  denies only when it resolves to `git`, `gh`, `curl` or an `at` grant command, or cannot be resolved.
- [ ] The merge fence matches `/merge` only as a path segment of a `gh api` or HTTP call; a read-only `gh api`
  inside `$( )` passes.
- [ ] Grant-module import detection matches a statement, never heredoc or quoted prose.
- [ ] `at grant --help`, `at grant list` and `at grant show` pass with a pipe to `head`, `tail` or `grep`.
- [ ] `git reset --hard` and `git clean` pass inside a repository under the session scratch or temp directory.
- [ ] `--force-with-lease=<branch>:<sha>` passes under the `force-own` rule above; the deny message for every
  other force form names that form.
- [ ] `block-dangerous-bash.sh`: the curl-pipe pattern does not match `\|` inside a quoted grep pattern; `&`
  followed by `wait` is not a detached process.
- [ ] One regression case per false positive; every existing deny case still denies (`a=g; b=h; $a$b`).

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/tests/test_git_rules.py`

### P2 (F8, F14, F15) — Coordinator and question gates

Files: `plugins/agents-core/hooks/coordinator-tools.sh`, `plugins/agents-core/hooks/hooks.json`,
`scripts/build.py`, `plugins/agents-core/lib/sup_guard.py`, `plugins/agents-core/lib/task_run.py`,
`plugins/agents-core/hooks/tests/test-hooks.sh`, `scripts/tests/test_codex_compat.py`

- [ ] The coordinator may read and write its memory directory, read its own run directory, read task output
  files, run `date`, and pipe an `at` command to `head`, `tail`, `grep` or `wc`.
- [ ] The question gate also refuses the Codex question tool in an armed run with unblocked work; the generated
  Codex hooks carry it. The actor checks that need a per-call agent id stay Claude-only.
- [ ] `sup-guard` allows `grep -E`, `tail` and `wc` on the supervisor's own tool results.
- [ ] A read-only headless reviewer gets a writable scratch root, `PYTHONDONTWRITEBYTECODE=1` and a pytest cache
  switch, so it can run tests; the repository stays read-only.
- [ ] Regression cases for each; generated files rebuilt.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/build.py --check`; `python3 scripts/tests/test_codex_compat.py`

### P3 (F9, F10) — Run guard: release, waits and one BLOCKED form

Files: `plugins/agents-core/hooks/run-guard.sh`, `plugins/agents-core/hooks/lib/run-open.sh`,
`plugins/agents-core/hooks/context-guard.sh`, `plugins/agents-core/lib/run_watch.py`, `plugins/agents-core/lib/at.py`
(run-guard subcommand only), `plugins/agents-core/hooks/tests/test-hooks.sh`, `scripts/tests/test_run_watch.py`

- [ ] `at run-guard release --reason` as in Interfaces; refused with one line otherwise.
- [ ] After three identical refusals in a row the guard lets the turn end and writes a `Note: guard loop` line.
- [ ] `Run: WAITING` is accepted for a live background subagent of this session.
- [ ] `Run: WAITING limit-reset` and `Run: WAITING merge` as in Interfaces.
- [ ] A task is merge-only when every phase is committed and its PR is open or `Awaiting merge:` is recorded;
  the guard then ends the run without `at pr merge` having run.
- [ ] In an armed run a `Run: BLOCKED` line that is not the Interfaces form is sent back with the class list. A
  BLOCKED that names a push or PR the git rules allow is sent back with the push command.
- [ ] Strict context mode lets the handoff note and the state commit through.
- [ ] With the watch on, an unsupervised `Run: HANDOFF` starts one fresh headless session on the same tasks,
  inside the watch budget; without the watch the stop message tells the owner the exact command.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/tests/test_run_watch.py`

### P4 (F2, F3) — Pull requests: ready and wait

Files: `plugins/agents-core/lib/pr_merge.py`, `plugins/agents-core/lib/check.py`, `plugins/agents-core/lib/at.py`
(pr subcommand only), `scripts/tests/test-at.sh`, a new `scripts/tests/test_pr_flow.py`

- [ ] `at pr wait`, `at pr ready` and `at pr note` as in Interfaces, tested against a stubbed `gh`.
- [ ] `at pr ready` never merges and never pushes a branch the git rules ask about or deny.
- [ ] `at doctor` warns when a code repository has no `ship` list.

Checks: `python3 scripts/tests/test_pr_flow.py`; `bash scripts/tests/test-at.sh`

### P5 (F11) — Review gates extend themselves inside the grant

Files: `plugins/agents-core/lib/peer.py`, `plugins/agents-core/lib/review_policy.py`,
`plugins/agents-core/lib/task_objective.py`, `plugins/agents-core/lib/grants.py`, `scripts/tests/test_review_policy.py`,
`scripts/tests/test-at.sh`

- [ ] At level `decide` or `full`, a push gate whose reviewed content hash changed opens a new gate by itself
  with a recorded reason (`auto: rebase onto <sha>`, `auto: fix after FAIL`), at most three per task; then the
  1.33 behaviour (follow-ups, `at peer cap`, continue).
- [ ] A peer run that returned no verdict (login failure, out of credits, policy refusal, killed) is not counted,
  and its reason is classified in the output: `credits`, `policy`, `login`, `timeout`.
- [ ] The default repair ceiling is the cap plus two; a round past the cap runs only while the blocking count
  reached a new minimum within the last two rounds.
- [ ] The implementer cap reads the phase allowance, so a granted extension works.
- [ ] `review cap` and `new gate` are not owner items at level `decide`.

Checks: `python3 scripts/tests/test_review_policy.py`; `bash scripts/tests/test-at.sh`

### P6 (F5, F6, F12, F17) — Rulings, settings adoption, contract drift

Files: new `plugins/agents-core/lib/rulings.py`, `plugins/agents-core/lib/at.py` (ruling, init, update, doctor),
`plugins/agents-core/lib/migrate.py`, `plugins/agents-core/seed/settings.json`, the seed statusline,
`scripts/tests/test-at.sh`, a new `scripts/tests/test_rulings.py`

- [ ] `at ruling add|list|match` as in Interfaces.
- [ ] `at init` and `at update` remove an `ask` rule the seed no longer has (`at pr merge:*`, `at pr stack:*`,
  `allowProtectedPush`), and replace the deny `Bash(git push --force*)` with forms that do not match
  `--force-with-lease`. `at doctor` warns while a repository carries one.
- [ ] `at doctor` compares the downstream "Autonomy and git" block with the seed: it lists seed bullets that are
  missing and lines that contradict them ("human action", "commit locally at L1"). `at update` inserts the
  missing bullets and leaves downstream-owned text alone.
- [ ] `at update` refreshes a statusline that is an older template copy; a customised one gets a warning.

Checks: `python3 scripts/tests/test_rulings.py`; `bash scripts/tests/test-at.sh`

### P7 (F13, F16, F17) — Lab leases, preview, status, landing

Files: `plugins/agents-core/lib/lease.py`, `plugins/agents-core/lib/at.py` (lab, status), `plugins/agents-core/lib/sup.py`,
`plugins/agents-tasks/skills/task-ledger/scripts/reserve_work_item.sh`, a seed `.agents/resources.json` example,
`scripts/tests/test_lease.py`, `scripts/tests/test-at.sh`

- [ ] `at lab claim|release|status` as in Interfaces; a stale holder's `stop` runs before the new `serve`.
- [ ] `at status` as in Interfaces.
- [ ] `at sup land` refuses only when a dirty or untracked path overlaps the paths the landing changes.
- [ ] The id reservation scans `_inbox/` and `_todos/` of every local ref and fails loudly when its state
  directory cannot be written.
- [ ] `at doctor` warns when a repository names lab hosts in its contract and has no `.agents/resources.json`.

Checks: `python3 scripts/tests/test_lease.py`; `bash scripts/tests/test-at.sh`

### P8 (F1, F3, F11, F12, F13) — Contract and skills say the same thing

After: P1, P3, P4, P5, P6, P7 (merge order only)

Files: `plugins/agents-core/seed/AGENTS.md`, `plugins/agents-core/skills/git-discipline/`,
`plugins/agents-core/skills/unattended-run/`, `plugins/agents-core/skills/execute-plan/`,
`plugins/agents-core/skills/ask/`, `plugins/agents-core/skills/subagent-protocol/`,
`plugins/agents-tasks/skills/complete-task/`, `README.md`, `CHANGELOG.md`

- [ ] The seed and `agents-core:git-discipline` say: the git rules decide a push; an owner-started run pushes
  and opens the PR where they allow it. "A push needs both" and "L1, no push" for owner-started runs are gone.
- [ ] `agents-core:execute-plan` records the effective level, runs `at pr ready` before "ready", waits with
  `at pr wait`, serves the `preview:` when the seed declares one, and never treats a limit as an owner block.
- [ ] `agents-core:unattended-run` has a default decision table (fix here, extend reviews while findings shrink,
  pick implementer and branch by convention, use declared lab resources under lease, take the recommended
  option and log a `Decision:`) and a named owner-only list equal to the BLOCKED classes. A root cause found in
  three rounds goes to `agents-core:colloquium`.
- [ ] `agents-core:ask` consults `at ruling match` before a question, records an owner answer that sets a
  standing preference with `at ruling add`, and adds a `Findings:` line.
- [ ] The Codex runtime reference names the Codex question tool and the peer failure classes.
- [ ] Every `SKILL.md` stays under 500 lines; skills are named by full id; `CHANGELOG.md` has the Unreleased entry.

Checks: `python3 scripts/build.py --check`; `python3 scripts/tests/test_skill_commands.py`

## Done when

- Every phase box is ticked, `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh` pass on the
  integrated branch, and the final review has no blocking finding.
- The replay of the recorded false positives (kept with the evidence) passes the P1 and P2 hooks, and the
  recorded correct denials still deny.
- The branch is pushed and its pull request is open.

## Owner actions

- Merge the pull request; release when wanted.
- In each downstream repository after the release: `at update`, then `at doctor`; remove contract lines it flags.

## Risks and unknowns

- P1 and P3 loosen guards. Each loosening has a deny case that must still deny; the security review covers both.
- `force-own` default `allow` may be too open for a shared branch; the hook requires the exact lease form.
- Auto-opened review gates spend peer quota; bounded at three per task.
- A headless restart on handoff spends tokens; only with the watch on and inside its budget.
- How `at update` treats a downstream `AGENTS.md` today is not read yet (P6 reads it first).
