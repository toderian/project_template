# Changelog

Notable changes to agents-template. All four plugins share the version of the repository.

## 1.42.0 — 2026-12-27

- **Sessions find each other.** `at sessions` lists the live Claude Code sessions of this repository and its
  worktrees, with status, name, folder, armed run and held leases. A new session gets one line when others are live.
  `agents-core:execute-plan` and `agents-core:execute-parallel` check it at the start of a run and before a merge to the
  default branch. `agents-core:subagent-protocol` references/other-sessions.md says when to write to another session,
  what the message holds, and that it is never the owner's approval. A commit nobody can explain goes to the live
  session first, then to the owner. One machine only; Codex sessions are not listed.
- **`at update` no longer fails on a cold Codex cache.** It asks Codex for this marketplace only. The unfiltered query
  first downloaded Codex's whole remote catalogue, which took over two minutes against a 15 second limit, so `at update`
  exited 1 although the plugins were installed.

## 1.41.0 — 2026-12-27

- **Opus on a routine role needs a reason.** The `spawn-model.sh` hook refuses `model: opus` on an implementer,
  execution worker, reviewer or researcher unless the prompt has a line `Opus reason: <why>`, whatever model the session
  runs on. `agents-core:subagent-protocol` lists the valid reasons: data loss or crash safety, a root cause still unknown
  after one attempt, a check that failed because the worker misunderstood, a dispatch the model policy puts on Opus
  (final review, a fix round past the cap), a usage limit, or the owner asked.
  Plan critics, security auditors and `general-purpose` agents are not affected, nor is `at task run`.
- **Sonnet first for more work.** Merges, concurrency fixes, phase reviews, audits and research start on Sonnet, and
  `--variant risky` is for data loss or crash safety. Reviews and audits go to `agents-core:reviewer`, not to the
  execution worker. The shared user rules say the same; `at update` writes them.
- **Model lab for these task types.** `workbooks/model-bench` has eight new cases, repeats, `scripts/compare-models.py`
  and `scripts/verify-cases.sh`. Sonnet 5.6 matched Opus 5.6 on 8 of 9 task types at about half the cost; the results and
  their limits are in `docs/resources/models/model-matrix.md`.

## 1.40.0 — 2026-12-25

- **Choose the model before the spawn.** `agents-core:subagent-protocol` has a decision order (`references/dispatch-details.md`
  §"Before you spawn"): no subagent, then a role card, then the cheapest model that fits the work, then how many.
  Research and shell work now have rows in the role table. A skill that spawns `general-purpose` without a model no
  longer passes the session's model on.
  The evidence is in `docs/meta/model-choice-for-subagents.md`.
- **Shared rules for every repository.** `at bootstrap` and `at update` write the spawn and context rules as a managed
  block in `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`, so repositories without the seed follow them too. The source
  is `plugins/agents-core/seed/user-rules.md`; text outside the block is kept.
- **Sonnet is the default subagent model.** `at init` sets `CLAUDE_CODE_SUBAGENT_MODEL` to `sonnet` in the repository's
  `.claude/settings.json`; `at bootstrap` and `at update` set it in `~/.claude/settings.json`. A value already there
  stays, and a model on the call or the agent card wins. In a seeded repository run `at init` and commit the result.
- **No subagent inherits Fable by accident.** In a session on Fable, a new `PreToolUse` hook refuses a fork, and an
  Explore, Plan or general-purpose spawn that names no model, which the default above does not cover. A call with
  `model: fable` passes. The shared rules and `agents-core:subagent-protocol` say what a Fable orchestrator keeps for
  itself and what it sends to cheaper models.
- **`agents-core:browser-checker`.** A Sonnet role card with the `chrome-devtools` MCP tools, for rendered and
  served-build checks. No card had browser tools before, so these checks ran as `general-purpose`.

## 1.39.0 — 2026-12-25

- **No half-finished feature.** A task that names a code repository must account for every other required repository
  of its area: in `Repos`, or in a new `Unchanged repos` row that says what was read there, with a path.
  `at run-guard arm` prints the missing ones at the start and `at task run-state check --final` fails on them.
  `agents-core:execute-plan` reports work as ready only when every pull request, the UI's included, is open.
- **No question about a pull request.** A `Needs you:` line above `Run: WAITING` that asks whether to push the work
  branch or open its pull request is sent back, and the owner is not notified. Protected branches, merges,
  releases, public repositories and runs the owner set below L3 may still ask.
- **See what filled a session's context.** `at context [--transcript PATH | --session ID] [--segments] [--detail]`
  reads one Claude Code transcript and prints compactions by trigger, owner prompts per segment, the context after
  a compaction, the largest sources of growth with their share, and the re-attached skills, marking those cut at
  20,000 characters. By default it takes the newest transcript of the checkout; with none it exits 3. A new
  command, with nothing to configure.
- **`agents-core:execute-plan` fits the per-skill re-attach limit, so a compaction no longer cuts it.** Its `SKILL.md` went from 35,119 to 16,969
  characters. Step detail is in references, read when the step starts and again after a compaction. The run-guard
  reminder asks to load the skill only when its text is missing or cut. Step numbers are unchanged. Update the
  plugin and restart the session.
- **At most 18,000 characters per `SKILL.md`.** The test suite of this marketplace checks it; skills of a
  downstream repository are not checked. `agents-core:unattended-run`, `agents-core:subagent-protocol` and
  `agents-tasks:knowledge-base` moved text to references: the same rules, less context used per re-attach.
- **A longer coordinator segment.** An armed Claude Code coordinator has a budget of about 170,000 tokens (was
  110,000), so more work fits before `Run: HANDOFF`. `git config agents.contextBudget` still overrides it. Codex
  keeps its rule.
- **Short replies from every agent type.** In armed and dispatch-first sessions, a `SubagentStop` reply over 15
  lines or about 1,500 characters is saved whole and the subagent is asked once for a short form ending
  `Saved: <path>`, with the full text under that path. A second long reply is saved before it passes. Dispatch-first
  sessions had no such cap before; in other sessions nothing changes. A reply with no agent id, or one that cannot
  be saved, passes whole. In dispatch-first mode a subagent in a linked worktree has its reply saved in the
  run-guard state directory, so `git worktree remove` does not delete it.

## 1.38.0 — 2026-12-22

Fewer stops on the owner. Recorded downstream sessions stopped to ask permission for commands the rules already
allowed, to hand the owner a `! command`, to wait for a merge, or on a question the run could decide. Run
`at init` and then `at doctor` in each downstream repository after updating.

- **One typed stop.** An unsupervised armed run may end a turn only on a wait or on
  `Run: BLOCKED owner-only: <class>: <item> | reply: <answer>`, with a class from the one list in `grants.py`.
  The free form is gone, and a missing `| reply:` is asked for once. `review cap` needs the run state's
  `Note: review cap reached:` line; `new gate` is refused at levels `decide` and `full`. `at sup ask` applies the
  same rule. A stop that only reports a push or pull request the git rules allow is sent back with the command.
- **Waits and endings.** Any running subagent of the session justifies `Run: WAITING`. A closed-out run whose task
  log holds `Awaiting merge: <url>` ends without `at pr merge`. A refusal the guard gave up on stays given up only
  while the reason, the open list and the guarded rows are unchanged, and a new give-up notifies the owner again.
  A handoff shows the resume command.
- **`at pr ready` and `at pr status --wait`.** `at pr ready --task <ID> [--dry-run]` runs the repository's `ship`
  list from `.agents/checks.json`: merge the base, bump, `at check`, push, open or un-draft the pull request; it
  never merges. `at pr status --wait S` polls the recorded pull requests (at most one hour) and writes `Merged:`
  to the run state. The seed settings do not allow `at pr ready`: it runs the commands of `.agents/checks.json`,
  so each harness permission mode decides, and `at init` removes the rule from settings that have it.
- **Owner rulings.** `at ruling add --class C --quote Q [--task ID] TEXT` and `at ruling list [--class C]` keep the
  owner's standing answers in `.agents/rulings.md` (merged by union). A ruling needs the owner's quoted words and
  is refused for release, deploy, data loss, credentials and merge, matched on the ruling's text as well as its
  class. A run reads the rulings before it asks.
- **Old settings and contracts are found.** The seed's force-push deny rules no longer match
  `--force-with-lease`; `at init` and `at addon enable` replace the old rule in an existing
  `.claude/settings.json` and say so, and refresh an unedited older `.claude/statusline.sh`. `at doctor` reports,
  and never writes: an `ask` rule for a command the seed allows, an AGENTS.md that forbids what the seed contract
  allows or lacks one of its autonomy bullets, and an older statusline. With the narrower deny, `--force-with-lease` on a protected branch is refused by the
  plugin's git hook only.
- **Review gates after a rebase.** A spent push review gate allows one more peer dispatch when the base has moved
  (`auto_gates` in `.agents/review-policy.json`, default 1, 0 off, none for a strict run). A spent gate that refuses another dispatch writes
  `Note: review cap reached: <kind> (<reason>)` when the review belongs to a run with a run state, an opened gate
  of the same kind retires the note (`Note: review cap passed:`), and `at peer cap` accepts the spent row. A peer reply without a
  verdict is forgiven twice per gate row; failures are classed `credits`, `policy`, `login` or `timeout`.
- **Coordinator fence.** An armed coordinator may read and write its memory directory, read its own run directory
  and this session's task outputs, run `date`, and pipe `at` output to `head`, `tail`, `grep` and `wc`. It may
  not run `at pr ready`, `at lease take --serve` or `at lease resources --health`; workers run those. A
  supervisor may `grep`, `tail` and `wc` its own tool results.
- **Codex.** The no-question-while-work-is-open gate is registered for the Codex question tools. A read-only
  Codex reviewer runs under a permission profile with a read-only root, network off and one writable scratch
  directory, and keeps `--sandbox read-only` where the CLI has no profile support.
- **Service leases and status.** `at lease take <res> --for ID [--serve]` holds a service or host that
  `.agents/resources.json` declares (port, serve, stop, health, url, restore) for a task; a hold of a closed task
  can be taken over after its server is stopped. `at lease resources --health` probes. `at task status --all`
  lists every armed run on the machine. `at sup land` leaves untracked files it does not touch alone. `at reserve`
  skips IDs used on other local and remote-tracking refs.
- **Lease push of a run's own branch.** A run may update the branch it created with one exact command,
  `git push <remote> --force-with-lease=<branch>:<sha> <branch>`, where the sha is the tip this checkout last
  pushed; `at task run-state init` records the branch. In an armed run `git update-ref` on `refs/remotes/` and
  writes into reflogs are refused.
- **Hooks.** Grant reads (`at grant show`, `check`) pass; `reset` and `clean` pass in a temporary
  repository in one strict form; the shell hook passes `curl … | shasum`, an escaped pipe and
  `at peer run … & wait`. The git, coordinator, run-guard, context-guard, owner-grant and supervisor-guard hooks run their
  own Python with `-I`, so a file in the repository cannot replace a module inside it. Calls through the `at`
  wrapper do not yet: `resource-lease.sh`, `session-drift.sh`, and the `at` calls of the run-guard and
  owner-grant hooks. In the run guard a matcher failure other than a timeout refuses the stop. Of 175 recorded false refusals of
  the git hook only 4 are recovered: relaxations for a variable as a command word, merge-like paths and `gh api`
  reads were removed after security audits found a merge bypass in each.
- **Contract and skills.** The seed contract and the skills `execute-plan`, `unattended-run`, `git-discipline`,
  `ask`, `subagent-protocol`, `supervise` and `complete-task` say the same as the tools: an authorised run decides
  inside its scope and logs it, never asks permission for an allowed command, never hands the owner a
  `! command` for one, and reads the owner's rulings first. The scripted driver's default level follows the
  contract.

## 1.37.0 — 2026-12-19

- **`at update` reaches every checkout.** It re-pins each Claude install record of every agents-template plugin:
  the user record from the home folder, each project or local record from its own checkout with its own
  `--scope`. It reports a record whose checkout is gone, and skips one at a linked git worktree, where Claude Code
  reads the main checkout's record. Before, it updated one record only, so other projects kept running old skills
  and an old `at` (seen downstream at 1.19–1.32 after 1.35 shipped). `at doctor --drift` names stale records of
  every plugin and of other live checkouts, and reads `CLAUDE_CONFIG_DIR`.
- **Full suites take turns.** A built-in `suite` resource covers full test suites and heavy builds (bare
  `pytest`, `npm test`, `vitest run`, `go test ./...`, `cargo test`, `make test|check`, `docker build`, `mvn
  package`, bare `at check`, …). The hook refuses such a command unless it runs as `at lease run suite --wait 60 --
  <command>`, which holds the host's one suite slot for exactly the command's life and queues behind the holder.
  A scoped run (a file, `-k`, `::node`, `--testPathPattern`) and quoted text never match. `-n auto` and
  `--maxWorkers=100%` are refused, wrapped or not: cap the workers. A repo or host entry named `suite` replaces the
  built-in, `"wrap": true` gives a declared resource the same rule, and `{"suite": null}` turns it off. A
  repo-specific suite script is declared per repo. Parallel suites of several sessions had OOM-killed each other's
  reviews and builds. The lease table lock waits at most 8 s, then fails open, and an auto lease stores only the
  command's first word.
- **One parallel pass per phase.** When the implementer returns, the tip is frozen and every required reviewer
  and the peer start in one message; a large code phase gets a spec-and-quality reviewer and a what-breaks reviewer.
  A reviewer that does not reply is dispatched once more, then its gate is parked; no repair opens on partial
  reports. Findings are merged by site into one fix round; the re-review (Claude and peer together) reads the fix
  delta. A phase's scoped checks run once, through `at task phase commit`; the full suite runs once per task, in
  the final round, or in a phase marked `Suite: required`. `at task brief --check` flags a fix brief whose `Check:`
  lines include the whole suite, also behind `at lease run`. Accepting a failing baseline needs the owner's quoted
  ruling, and a peer finding needs no reproduction path to be fixed.
- **No question while work is open.** In any armed run, `AskUserQuestion` is refused while a row is implementing,
  reviewing or fixing, or is pending and not after a parked or blocked row: park the question in `state.md` as
  `Note: parked: owner-only: …`, keep `Needs you:` above the `Run:` line, and go on. It is allowed once nothing
  unblocked is left, at closeout, before a run state exists, and when the state file cannot be read.
- **Lanes refill.** execute-parallel starts every ready unit at launch (up to 3 lanes) and refills a slot as soon
  as a lane merges or parks: `at task waves <ID> --done P1,P2 [--running P3] [--parked P4]` prints `ready: …`
  (`--done none` before the first merge; an archived child counts as done). Lanes merge as they finish, in the
  recorded order where one exists, with the merged lane's scoped checks; the full suite runs once at closeout. The
  scripted `at task run --lanes` driver still runs wave by wave.
- **Notifications are visible.** `at run-guard arm` says when no notify command is set (a supervised worker
  excepted): every `WAITING`, `BLOCKED`, `HANDOFF` and `DONE` notice of the run would reach nobody. `at notify`, `at
  doctor` and arm resolve the command the same way; a blank `AGENTS_NOTIFY_CMD` now falls back to `git config
  agents.notifyCommand`. A `WAITING` line names what runs, what is next and an ETA. `at bootstrap` and `at
  update` set `git config --global agents.notifyCommand` when none is set and a notifier works on the host: a
  paired Moshi (`moshi-hook notify ... --title`, which also reaches a headless host's owner by phone), else
  `notify-send` with a desktop session; otherwise they print what to set.
- **Notifications are per chat.** A chat's run notices (run guard, run watcher, grants) are sent only after the
  chat opts in with `agents-core:notify` or `at notify on`; `at notify off|status` switch and show it. The default
  is opt-in; `git config agents.notifyChats all` (or `AGENTS_NOTIFY_CHATS=all`) restores notices from every chat.
  Notices with no session (supervisor, manual tests) are always sent. `at run-guard arm` says when the chat is off.

## 1.36.0 — 2026-12-18

- **The final round starts in one message.** execute-plan step 6 starts the final checks, the blind validator,
  the unanchored reviewer, the peer review and the focus seats together, each long command as its own
  `at job`, and waits once per lane. The seed gains a "Parallel by default" principle.
- **Fan-out review.** A code diff that spans two or more path areas gets 2-3 focus seats beside the peer:
  `at peer run --role reviewer --gate phase`, one per disjoint path set, outside the push gate (no run, no
  stamp, no park). Every lane's confirmed findings go into one frozen list, one repair fixes it, and the
  peer re-runs once.
- **A gate can end early.** `at peer cap --early "<reason>"` stamps `FAIL-AT-CAP` before the three runs are
  spent, once the gate holds a saved reply. The reason is `Ruling: <the owner's words>` or exactly
  `no new reproduced [C]`. A gate whose reviewed work was merged counts as new: `at peer cap` refuses there.
- **A first timeout retries at once.** In a required checkout the first peer timeout exits 7 with a
  `RETRY NOW:` line that names twice the timeout, with no park and no notice; a second in a row parks as
  before. `at task run` makes that retry itself.
- **`[C]` calibration.** Every reviewer brief sent through `at peer run` carries: mark `[C]` only with a
  reachable production input.
- **Closeout reuses reviews.** complete-task and verify-task reuse a passing final review and push stamp for
  the current tree instead of dispatching new reviewers.
- **Seed.** `seed/AGENTS.md` is back to 193 lines, so a migrated heavy repository stays within 200.
- **No silent supervisor.** `at sup watch start` refuses without a notify command (`--no-notify` to override),
  `at sup status` shows `NOTIFY OFF`, and the watcher logs `(notify off)` instead of `notified` when nothing was
  sent.
- **The supervisor fixes a refused landing.** A refusal the worker can fix restarts its worker with the reason
  (`land_repairs`, default 2); any other refusal is a blocking owner entry.
- **Stalled packs reach the owner.** A running pack with no live worker for `pack_stall_minutes` (default 15)
  gets one blocking entry and a notice.
- **Briefs.** `at task brief --check` flags a `Check:` that says "as before" and a one-at-a-time resource
  without `at lease`.
- **`at job`.** Waits default to 170 s in Claude Code (`AGENTS_JOB_WAIT_TIMEOUT` overrides); `at job wait`
  finds a job started from another checkout.
- **Chains.** `at task status <PARENT>` reports an armed chain; execute-plan logs a delegated review cap as a
  `Ruling:` at the start, and a missing push stamp becomes a closeout line, not a question.
- **Migration.** Set `git config agents.notifyCommand '<command>'` in each supervised hub before
  `at sup watch start`.

## 1.35.0 — 2026-12-15

- **Tool-owned stops reach the owner.** Every `Owner only:` line now carries five acts the tools refuse to
  every agent: `review cap`, `new gate`, `provider login`, `peer disable` and `token budget`. At any
  autonomy level a worker stops on `Run: BLOCKED owner-only: <act>: <details>`, `at sup escalate` takes
  them, and the tick escalates them instead of answering "stay parked".
- **A spent gate can land.** A FAIL-AT-CAP stamp from `at peer cap` counts as the peer's evidence for the
  final and closeout checks and for `at sup land` when every follow-up id it names is in the task file.
  The native reviews still need their PASS.
- **Budget per task, not per session.** The watcher sums a task's spend over all its sessions.
  `token_budget_per_task` defaults to 5M (0 = off). Past it the worker stops for the owner on
  `token budget` instead of closing out.
- **The owner overrules an answer.** `at sup answer <Q-id> '<text>' --owner` on a question the supervisor
  already answered replaces that answer and reaches the worker.
- **Instructions by number.** `at sup instructions` numbers the standing instructions;
  `at sup drop-instruction <N>` removes one.
- **Landing refusals name the paths.** A dirty hub or task worktree refusal lists the uncommitted paths.
- **Known limits.** Landing still needs a clean hub checkout, and hub commits by other sessions can still
  stale a task's evidence. The FAIL-AT-CAP credit reads a stamp in the local git directory, so it holds
  only on the machine that ran the gate. These changes ran in tests only.

## 1.34.0 — 2026-12-15

- **A check on every push.** `at check --install-hook` writes a git `pre-push` hook into a code checkout. It
  refuses a push of a commit that carries `.agents/checks.json` and has no stamp of a passing `at check`, from
  an agent or from the owner's shell. `--uninstall-hook` removes it; another pre-push hook is never
  overwritten. `at doctor` warns when a code repo has the check list and no hook.
- **`at task brief --check FILE`.** Names each line a hand-written implementer brief lacks: `Scope fence:`,
  `Out of scope:`, `Delete:`, `Size:`, `Check:` and `Report:`. `agents-core:subagent-protocol` asks for it
  before the dispatch.
- **A model after a usage limit.** `at models resolve <role> --fallback` prints the same provider's next
  model, stronger first and never `frontier`. A dispatch that a limit stops is re-dispatched once on it.
- **Delivered means pushed with a pull request open.** `at sup done` ends each branch line with
  `pushed to <remote>` or `NOT PUSHED` and the push line. `agents-tasks:complete-task` checks both before the
  archive.
- **Settings adoption removes dropped rules.** `at init` removes the ask rule for `agents.allowProtectedPush`,
  which made an owner confirm a push twice; `at doctor` warns while a repo carries it.
- **Ship checklist.** The seed's Commands slot names a `ship checklist` line; `agents-core:git-discipline`
  does every line of it before a pull request.
- **Migration.** Run `at check --install-hook` once in each code checkout that has `.agents/checks.json`, and
  `at init` in a repo that `at doctor` warns about. `git config agents.checkRequired false` switches the hook
  off in one checkout.
- **Known limits.** `git push --no-verify` skips the git hook. The push state of `at sup done` reads the
  remote-tracking refs without a fetch. These changes ran in tests only, not yet in a live downstream run.

## 1.33.0 — 2026-12-15

- **A review stamp means a clean PASS.** `at peer run` writes the push stamp only when the reply is a clean
  PASS. A push gate holds three saved replies; a dispatch that saves no reply uses no run. A push of the
  reviewed branch does not start a new budget; the reviewed commit reaching a protected branch does.
- **`at peer cap`.** With the runs spent and findings still open, `at peer cap --report <reply> --followup
  <ID>...` stamps the commit as `FAIL-AT-CAP`, records the follow-up tasks and prints the open findings for the
  pull request, criticals first.
- **An unavailable required peer parks the push, not the run.** `at peer run` prints `PARKED:` and writes
  `Parked: peer review, retry after <time>` for the run state. It retries hourly, notifies the owner at once and
  asks after 24 hours whether to keep waiting or switch the checkout to `warn`. In `warn` the push goes ahead
  and the pull request says the peer review was skipped; no other reviewer takes the peer's place.
- **One reviewer per phase, two fix rounds.** Small mode sends one `Stage: both` reviewer per phase; large mode
  keeps its spec and quality reviewers. The phase fix cap is two rounds. A run adds a round only where a
  committed review policy sets `repair_ceiling` above the cap.
- **Final review.** `agents-core:spec-validator` runs before the final reviewers and adds 5 to 10
  fault-injection probes on the public interface; a crash, hang, data loss or broken criterion is a `[C]`
  finding with its reproducing command. New `at peer brief --goal G --out F` writes the final peer brief with
  fixed relevance, reproduce and consequence lines.
- **Authorised runs keep going.** Past the context budget, a phase start, a brief or an implementer dispatch
  runs with an advice note; `git config agents.contextGuard strict` keeps the refusal. An authorisation given
  in chat covers the work up to merge-ready.
- **Worker cards.** The implementer deletes what its change makes obsolete, names tests after behaviour and
  reports `git diff --stat`. The execution worker verifies checkout, branch and HEAD before it acts, runs
  `at check` before a push and writes no product code. `at doctor` warns on a code repo without
  `.agents/checks.json`.
- **Worktrees.** New `at worktrees` lists a repo's worktrees and marks the finished ones; `prune --yes` removes
  them. `agents-core:git-discipline`: one branch and one pull request per repo for a parent task.
- **Fixes.** A text tool that only reads the words `at pr merge` passes the push hook. A migration commit
  carries no agent trailer.
- **Migration.** A review that is not a clean PASS no longer lets a push through: fix and re-run with
  `--rerun`, or use `at peer cap` at the cap. `at review-policy` loses `--prepare` and `--before`; `--record`
  needs no token. A script that matched `BLOCKED:` from a required `at peer run` matches `PARKED:` now. A repo
  that wants a third phase fix round sets `fix_cap` in `.agents/review-policy.json`.
- **Known limits.** `at peer cap` checks the form of a follow-up ID, not that the task exists. The stamp,
  budget, park and probe changes ran in tests only, not yet in a live downstream run.

## 1.32.0 — 2026-12-15

- **A check before a push.** New command `at check`. A code repo lists its checks in `.agents/checks.json`: the
  commands to run (`commands`, each with a `name`, a `run` line and `timeout_minutes`), the base branch, limits
  and accepted exceptions. `at check` runs the commands on the committed tree and reads the diff against the
  base. It fails on a new module that no runtime code imports, a test named after a review round or a task ID,
  a fixture over `fixture_lines`, and test lines over `test_ratio` times the source lines. A pass writes a stamp
  for that commit. The push hook refuses a push of a commit whose tree carries `.agents/checks.json` and has no
  stamp. `accept` entries keep a named exception with a reason.
- **Scope changes re-baseline the code.** `agents-core:execute-plan` step 5.12: when the scope narrows, the
  coordinator decides keep or drop for each file in the same turn as the plan, parks dropped work on
  `park/<TASK-ID>` and runs `at check --skip-commands`.
- **Wired means runtime reach.** `agents-tasks:verify-task` counts a criterion as wired only when runtime code
  reaches it; reach from tests alone is a finding.
- **A `frontier` model tier.** `model-policy.json` gains a tier above `top` (Claude: `fable`). No role uses it and
  the upward fallback never reaches it; only `at models resolve <role> --tier frontier` does, when the owner asks.
- **Migration.** A code repo adds `.agents/checks.json` to turn the gate on; without the file nothing changes.
  `git config agents.checkRequired false` turns the push requirement off in one checkout.
- **Known limits.** `at check` finds unused modules in Python and TypeScript/JavaScript only; a module loaded by
  name (a plugin) needs an `accept` entry. A coordinator may not run `at check`; a worker does. The peer review
  stamp still records that a review ran, not that it passed. `at check` ran in tests and on one past downstream
  commit, not yet in a live downstream run.

## 1.31.0 — 2026-12-15

- **Shared resources.** A repo lists the things only one session may use at a time (a lab container, a scan
  target, a shared checkout) in `.agents/resources.json`; the host list is
  `~/.config/agents-template/resources.json`. Each entry has a name, the regular expressions of the commands that
  use it and `idle_minutes`. The new hook `resource-lease.sh` gives the first session that runs a matching command
  an automatic lease, renews it on every later matching command and frees it after `idle_minutes` without one.
  Another session is refused with the holder, the queue and the line to queue with. `at lease resources` lists
  them.
- **A queue.** `at lease take|run` accept `--wait MIN`: first come, first served, and a taker without `--wait`
  is refused while others queue. `at lease list` shows who waits. This replaces `pgrep` and `sleep` loops.
- **A stuck session no longer blocks a resource.** An `at lease take` lease of a declared resource that is past
  its TTL and unused for `idle_minutes` passes to the next taker. An entry's `restore` command runs first; when
  it fails the resource is owed and the owner clears it. `at lease run` leases never pass.
- **Colloquium.** New skill `agents-core:colloquium`: three to five subagent seats argue fixed, opposed positions
  over two rounds, then a separate judge writes the decision and keeps the dissent. It is the planning default
  for large, multi-repo, hard-to-reverse or owner-marked important work.
- **Base sync scaled to the conflict.** `agents-core:git-discipline` gains "Syncing a branch with its base":
  with no file overlap and only mechanical conflicts, run the targeted tests and push; the full gate and the peer
  review are for overlap or a behaviour conflict. A dispatch brief splits a quick fix from its long proof and
  names the lease of each shared resource.
- **Hooks that refused ordinary work.** An agent may write `.env` files by default; the guard is opt-in
  (`git config agents.protectEnv true` or `AT_PROTECT_ENV=1`). `.creds/`, secrets, credentials, private keys,
  `.git/`, `.ssh/` and `.aws/` stay refused. An armed coordinator may load the skills `agents-core:execute-plan`
  hands off to. A `--format` flag next to a python command no longer reads as a call into the grant modules.
  A handoff note that quotes `at task phase start` passes the context guard.
- **Codex.** The current Codex CLI pin is 0.177.4.
- **Migration.** A repo that relied on the `.env` guard sets `git config agents.protectEnv true`. A repo with a
  lab adds `.agents/resources.json`; without it nothing changes.
- **Known limits.** A resource has one holder: no counted leases. A long job that sends no commands must run
  under `at lease run`, or its automatic lease frees under it. A coordinator and its subagents are one holder.
  A supervised session skips the hook and keeps `at sup need`. The resource hook, the queue and the takeover
  ran in tests only, not yet in a live multi-session lab; the colloquium has not run on a real planning question.

## 1.30.0 — 2026-12-06

- **Standalone plans close cleanly.** The execute-plan closeout now commits the run's replies and late reports and
  leaves a clean tree. A coordinator whose standalone plan has a current plan receipt can use Bash and Write
  without waiting for a Stop; a missing, invalid or stale receipt keeps the tool gate closed.
- **No dead Agent hook in Codex.** The generated Codex hooks no longer carry the `Agent` matcher, which Codex does
  not fire.
- **A rule command that runs.** The git guard `BLOCKED:` and `PARKED:` messages both print the full rule command
  with the hook's own plugin path, quoted.
- **Peer state in `at run-guard arm`.** Arming a run guard now prints whether the peer is enabled and whether `at`
  is on PATH.
- **Reply save with a note.** A subagent report path followed by a parenthesised note is still saved.
- **Codex pin.** Releases and CI check Codex CLI 0.174.0; CI still tests the supported minimum, 0.147.0.
- **Known limits.** A plugin path containing `'` or ` (` still breaks the quoted command or the note strip. The
  plan receipt is an unkeyed hash. Open items: `final/followups.md` of the run.

## 1.29.0 — 2026-12-06

- **A yes that names the push.** A parked push now keeps its branch and tag names. A short yes that names one of
  them ("yes, push 1.28.0") releases it for 30 minutes, whatever the owner said in between. A bare yes still counts
  only when no other prompt came after the park; after an unrelated prompt it releases nothing and the agent is told
  to issue the push again. A `release.sh` push carries its tags, so the named yes covers the whole command.
- **A grant command that runs.** The `PARKED:` message now ends with the rule command using the hook's own plugin
  path, so it works before `at update` puts a current `at` on PATH. The printed command is a template: it names
  this repo (`.`) and `allow`.
- **Reply cap for subagents.** In a session with an armed run guard every subagent is held to 15 lines. An
  over-cap reply is saved under the run directory (`_runs/<id>/replies/`), refused once, and the agent is asked for
  status, verdict and the path. A second long reply passes with a warning, so no subagent can loop.
- **Context budget on by default.** An armed Claude Code coordinator gets the 110k context budget on by default,
  also when `autoCompactWindow` is set, and the guard also runs before an `Agent` dispatch. Codex keeps its
  earlier rule.
- **Known limits.** The `BLOCKED:` deny message still names the bare rule command. The plugin path in the
  printed command is unquoted. A guessed word such as `do` can still be used as a tag name to make a yes count as
  named; "go to master" counts as a named yes. The `Agent` matcher is probably dead in Codex. The live probe of
  the context guard after `at update` has not run. Open items: `final/followups.md` of the run.

## 1.28.0 — 2026-12-06

- **Git rules per repo.** The owner sets what an agent may push and merge with `! at grant rule <.|*|host/owner/name>
  <push|merge> <branch|glob> <allow|ask|deny>` (`rule unset ...` removes one; `at doctor` shows the rules).
  Defaults: a push to `main`, `master` or `develop` asks, other branches are allowed, a merge asks, a hub repo
  allows a push on every branch, force push is always refused.
- **Ask.** An `ask` rule makes the hook park the action (`PARKED:`). The agent asks in chat, keeps a `Needs you:`
  line and goes on with other work. The owner's plain yes (yes, y, yep, yeah, ok, okay, sure, go ahead, do it, go,
  push it, merge it; alone in the message, within 10 minutes) releases that one action. `BLOCKED:` is a deny rule:
  no retry. A subagent runs `at pr merge --no-ask`; the parent session does the asking.
- **Release phrase removed.** `release push <X.Y.Z>` records nothing. `scripts/release.sh <X.Y.Z> --push` prints the
  push command; the agent issues it and the rules decide. No typed phrase exists: the rule decides.
- **Migration.** `agents.protectedBranches` no longer decides pushes; it only picks the branches the review and
  stack-lease checks cover. To ask or refuse on another branch: `! at grant rule . push <branch> ask` (or `deny`).
  To stop being asked for a repo: `! at grant rule . push master allow`.
- **Checks.** The hooks ran inside real Claude Code and Codex sessions (the owner's prompt and the subagent id were
  fixture payloads): `ask` parks, a plain yes releases once and only in its own session, a subagent is refused,
  Codex gets `PARKED:` as a block. Custom allow, deny and hub rules were not run live (the fence refuses agent
  writes to a grant store): hook unit tests.
- **Known limits.** A push through a repo script or make target, a git alias, `bash -c "x; git push"` or a script
  written to disk and then run is outside the hook. An unresolved push destination takes the strictest rule, so a
  yes for one repo can pass the same unresolved form for another within 10 minutes. A recorded yes sends no
  notice. A stack-lease force push ignores an owner deny on that branch (armed runs only). Glob spellings of the
  grant hook and module names pass the store fence.

## 1.27.1 — 2026-12-06

- **Resume by default.** Follow-up work goes to the thread already dispatched for that role and lane. Fresh
  threads stay for reviewers, a model or effort change, a new phase, a thread past its budget, a new session or a
  dead thread. The run reuses one idle execution worker.
- **Worker cards.** Both cards say how to run a command over two minutes (`at job run --wait`) and forbid
  `pgrep`, `sleep` and `until` loops outside it. The execution worker leaves no untracked run output.
- **Report path.** The report contract states the repo-relative `Report:` path form; an absolute path is not saved.
- **Coordinator gate.** The armed coordinator may call `ListAgents`. `agents-core:execute-plan` checks a gated
  last step before the first dispatch and saves memory after the run closes.

## 1.27.0 — 2026-12-06

- **Checks as jobs.** A recurring check runs as a job (an `at job run` loop and one `at job wait`), not as a
  model thread. Rule 1 of `agents-core:dispatch-first` no longer sends waits to a thread.
- **Cheaper shell work.** Shell work that fits no role card goes to `agents-core:execution-worker` instead of
  the general-purpose agent. The first call costs about 13k tokens instead of about 40k.
- **Thread limits.** Briefs carry a context budget and a write-as-you-go line. At most 3 heavy threads run at
  once. A failed thread is resumed, not re-dispatched.
- **Drift warning.** `at doctor --drift` warns when the active user or project install record is behind the
  marketplace version.
- **Unused connectors.** The seed `settings.json` denies the claude.ai connectors Asana, Atlassian, Box and
  Canva with four bare `permissions.deny` rules.

## 1.25.0 — 2026-12-03

- **Decide by default.** An owner-started run (armed by `agents-core:execute-plan`, or a task in an open pack)
  reads autonomy level `decide` unless the owner set another. The owner sets one with a whole-line message such
  as `decide for <TASK-ID>` or `autonomy strict <TASK-ID>`.
  - Every coordinator applies two decision classes: it decides and logs a `Decision:` line for a decide-class
    item, and parks an owner-only item and keeps working. Another repair round is never an owner question.
  - Parked notes carry their class: `Note: parked: decide: …` or `Note: parked: owner-only: …`. At level
    `decide` or `full` the run guard refuses an owner-only stop while a `decide` park is open.
  - A coordinator re-validates the remaining plan after each phase and drops a step that existing evidence
    covers or whose `Needed-if:` is false, with a `Decision: drop` line and a `[~] Dropped:` item.
    `agents-tasks:verify-task` checks each drop. A supervisor denies a lab request for a dropped step.
  - An ask whose text is already open for the task is re-surfaced, never queued twice.
- **Review convergence.** Reviewers tag each finding `(diff)`, `(adjacent)` or `(pre-existing)`; an untagged
  finding counts as `(diff)`.
  - Only a `(diff)` finding that is critical, an unmet acceptance criterion or a failed check blocks. Every
    other finding goes to `phase-N/followups.md` or `final/followups.md`, and closeout files it as a task or
    an inbox idea.
  - Review tiers are `small`, `normal` and `risky` (`large` is the old name of `risky`). `at task run --mode
    auto` picks `risky` on `--security`, a Design section or `Execution: orchestrated`, else `normal`; the phase
    count no longer selects a tier. `normal` adds the security reviewer on a security-relevant path.
  - Each review round records its blocking count. While it shrinks, a supervisor at level `decide` or `full`
    extends a gate up to its repair ceiling (5 for a phase, 3 for the final review, or `repair_ceiling` in
    `.agents/review-policy.json`) with `at task objective extend … --authorized-by supervisor:<profile>`.
  - `agents.peerRequired` takes `true`, `warn` or `false`. Unset means `warn` where a peer is listed: a missing
    peer review is reported and nothing is refused. When the calling CLI is the only one listed, a fresh
    read-only session of it reviews as a self-peer, which satisfies only the generic `peer` provider.
- **Parallel by default.** `at task waves <TASK-ID>` prints the wave plan of a multi-part task from its
  `After:` and `Files:` lines. A wave with two or more units selects the parallel rung without asking.
  `at sup pack` is parallel by default, with `--serial` to run one task at a time, and `at sup ready --pack`
  warns about a task whose wave plan has problems.
- **Fewer hook false positives.** The dangerous-git hook splits command segments outside quotes, so plain
  greps, test runs and quoted text no longer trip the grant and merge fences. The run guard accepts a
  coordinator `Run: WAITING` line when any word on it is a live task or timer ID, or when exactly one
  subagent is in flight.
- **Model policy.** `plugins/agents-core/model-policy.json` names the provider, model and effort of each
  role; a repo overrides any key in `.agents/model-policy.json`. `at models show` prints the merged policy and
  `at models resolve <role> [--provider P] [--variant V]` one role.
  - `at task run`, `at peer run` and supervisor workers take their defaults from it. A CLI flag still wins.
  - The agent cards' `model:` and `effort:` must match it; `build.py --check` fails when they do not. The
    implementer, reviewer, researcher, spec-validator and execution-worker cards moved from Opus to Sonnet.
  - A Codex dispatch passes a cyber access program only when the policy sets `codex_cyber`. The shipped
    policy sets none, so Codex no longer runs under Daybreak Blue by default.
- **`oc-glm`, an opt-in implementer backend.** `at task run --harness oc-glm` runs implementers on GLM
  through a local OpenCode wrapper and falls back to the native harness with a `Decision:` line. A quota
  error starts a one-hour cooldown. GLM never reviews a gate: `at peer run --advisory` runs it as an extra
  opinion with no stamp.
- **Release push.** An agent never pushes a protected branch, and the `agents.allowProtectedPush` override is
  gone from the hook and the seed settings. The owner pushes, or types `release push <X.Y.Z>`; then
  `scripts/release.sh <X.Y.Z> --push` pushes the branch and the tag in one atomic push and ends the grant.
- **The coordinator runs `at`.** A coordinator session may run any single plain `at` command itself (no
  shell syntax), and read a background task's output file. Git, edits, tests and commits stay with workers.
- **A release runs the suite once.** With the pre-commit gate installed, `scripts/release.sh` lets the hook
  run the full suite at the release commit instead of running it before the commit as well.
- **Model bench and model matrix.** `workbooks/model-bench/` holds a rerunnable headless-agent benchmark
  (claude, codex and oc-glm providers). `docs/resources/models/model-matrix.md` records the dated model
  lineup and the lab results behind the policy defaults.
- `at task size` reads non-ASCII paths correctly.
- Passive maintenance status reads an accepted set of tasks from one local checkpoint
  (`at sup status --maintenance-snapshot FILE`) and verifies closeout against the checkout it names.
- Dispatch-first mode (opt-in): type `dispatch on` / `dispatch off` in a session, or run `at dispatch enable|disable|status` for a checkout. While on, the main session dispatches work to background subagents, ends its turn so the owner can keep talking, and relays results. The rules are re-injected at session start and after compaction; in Claude Code the seventh direct work call of an owner turn is refused once, then the turn continues. Skill: `agents-core:dispatch-first`. Codex gets the rules without the per-tool nudge.

## 1.24.1 — 2026-12-03

- Translation and documentation maintenance runs keep their declared provider through the final review, and
  bind the final approval, usage and archive evidence to the reviewed content.
- A resumed maintenance session reads a bounded local checkpoint, and reuses local check results and handoff
  receipts instead of another model call.
- Usage reports attribute scripted and native maintenance sessions per task. `at doctor` can show context
  settings on request.
- A maintenance task held at its repair limit names the next authorized action while other work continues.

## 1.24.0 — 2026-12-02

- `at task report --usage` reports Codex usage by role, linked to dispatch receipts.
- `at run-guard disarm` validates its arguments before it touches the guard, so a help request no longer
  disarms a running watcher. Phase commits recorded for another checkout are verified in that checkout.

## 1.23.5 — 2026-12-02

- Task authors and coordinators identify phases and child tasks that can start together and record their dependencies.
- Task startup chooses branch names from repo conventions, with `task/<TASK-ID>` as the fallback for tracked tasks.
- Claude coordinator wait instructions put the registered task or timer ID first. The Monitor hook directs coordinators to worker completion notifications or tracked output.
- Supervisors can check a task's effective decision level. Repeated landing attempts with the same refusal share one open notice.
- CI and releases check Codex CLI 0.173.0. CI also tests the supported minimum, 0.147.0.

## 1.22.0 — 2026-12-01

### Added

- **Owner grants.** The owner gives a run merge or autonomy rights before it starts or while it runs, and only
  the owner can:
  - a prompt that holds nothing but the phrase: `allow merge <TASK|pack>`, `revoke merge <TASK|pack>`,
    `autonomy <strict|decide|full> <TASK|pack|profile>`;
  - or the shell, `! at grant merge|revoke|level …`.

  Grants live outside the repo in `${XDG_STATE_HOME:-~/.local/state}/agents-template/grants/<repo-key>/`. A
  task's grant wins over its pack's, and a pack's over its profile's. A profile cannot grant a merge.
  `at grant show|check` reads them. Codex takes typed grants too.
- **`at pr merge <PR-URL> --task <ID>`**, the one way a run merges.
  - **Hub PRs** merge on their own once open and green, and the remote branch is removed. A hub is either:
    - a repo the owner marked with `at grant hub <path>`;
    - or a docs/.config-only PR in the ledger repo while the code lives elsewhere.
  - **A code PR** needs the owner's merge grant, green CI, the review stamp and a passed verify newer than the
    head. Otherwise it is recorded as `Merge pending:` and the owner is notified once.
  - A pending merge never stops a run. `at pr stack` starts dependent work on the PR branch. `at pr status`
    shows where each PR stands.
  - A repo that owns its `.claude/settings.json` adds `Bash(at pr merge:*)`, `Bash(at pr stack:*)` and
    `Bash(at pr status:*)` to its allow list by hand.
- **Runs stop only for owner-only items.** A run whose task has an `### Unattended run` section or a grant is
  strict: `Run: BLOCKED` passes only as `owner-only: <item>` matching the task's `Owner only:` line, or the
  default line "code-repo merge (unless granted), release, deploy, anything that loses data or evidence". A
  merge stop is sent back in every run. A task that only awaits the owner's merges ends as DONE with the PRs
  listed.
- **Supervisor autonomy levels.** `strict` behaves as today. `decide` answers worker questions with a recorded
  `Decision:` and escalates only `Owner only:` and data-loss items. `full` also decides `Owner only:` items. A
  child whose sibling's code PR is pending starts stacked on it instead of being parked. `at sup level` prints a
  task's level, and `ready --pack` shows the level and merge grant.
- **Permission prompts notify the owner** in an armed run, once per prompt and session within 10 minutes. A
  supervised worker also queues a notice. Codex gets no prompt notification: it has no Notification hook.

### Changed

- In an armed run, raw merges (`gh pr merge`, merge API calls and the GraphQL merge mutations, including ones
  built from variables) are denied in favour of `at pr merge`. A stacked branch may be force-pushed only with
  the pinned `--force-with-lease=refs/heads/<b>:<sha>` form.
- `at notify` exits 1 when a configured send fails.

## 1.21.0 — 2026-12-01

### Changed

- **Autocompaction replaces the context hand-off.** Where the repo's `.claude/settings.json` (or
  `settings.local.json`) sets a positive `autoCompactWindow` (the seed sets 300000) and
  `git config agents.contextBudget` is unset, the run guard has no context budget: the harness compacts and
  the run continues from `state.md`. An explicit `agents.contextBudget` brings back the `Run: HANDOFF` stop.
  Once a compaction brings the context back under the budget, the next brief or commit clears the stop,
  with no re-arm. The budget note offers `/compact`.

### Fixed

- **The run guard works in Codex.** `at run-guard arm` reads `CODEX_SESSION_ID` when `CLAUDE_CODE_SESSION_ID` is
  unset, and a Codex Stop hook holds the turn like Claude's. `arm --watch` is refused in Codex (exit 2): the
  watchdog restarts only Claude sessions. `at peer run` and `at task run` strip the other harness's session
  variables from the child, so a peer never arms or leases under its parent's id.
- **The context budget reads a Codex rollout** (`last_token_usage.input_tokens` of the last `token_count`).
- **Headless Codex runs its hooks after an update.** Codex trusts each hook against a hash of the plugin's
  contents, so every `at update` left the agents-core hooks untrusted; a headless `codex exec` cannot show the
  trust prompt and skipped every untrusted hook silently, the git and bash guards included.
  `at peer run` and `at task run --harness codex` now pass `--dangerously-bypass-hook-trust`. It applies to every
  enabled hook of that run, not only agents-core. An interactive Codex still needs `/hooks` once per update.

## 1.20.0 — 2026-11-30

### Added

- **Peer implementer, on the owner's word.** When the owner asks in chat ("let Codex implement, you supervise"),
  execute-plan writes `implementer: <codex|claude>` and a `Decision:` line with their words into that run's
  `state.md`; `at peer run --role implementer --state <state.md> --phase N` then lets the other CLI implement each
  phase while this session reviews and commits. It refuses without the `implementer:` line (exit 2), works only in the
  `code_repo:` checkout on its `branch:`, stops at 4 counted runs per phase (exit 5) and exits 6 if the peer
  moved `HEAD`. Nothing persists past the run.
- **Stale plugin cache shown.** `at doctor` (WARN) and the session-start line (`at doctor --drift`) say when the
  newest Claude or Codex agents-core cache is older than the marketplace, and name `at update`. A machine on a
  cache older than this release runs that cache's own `at`, so the line appears only after one `at update`.

### Changed

- **Briefs name the code checkout.** `at task brief` adds a `## Code checkout` section (path, branch) when the
  run's `state.md` sets `code_repo`.
- **`at task run` refuses a run whose `code_repo` is another checkout** (exit 2, before any dispatch): the driver works only in the hub.
- **Never call `codex exec` or `claude -p` by hand for a role**; `at peer run` and `at task run` carry the model,
  Daybreak flags, scope fence and caps.

### Fixed

- `scripts/tests/run-all.sh` unsets `GIT_INDEX_FILE`, which git exports to the pre-commit hook and which broke
  every worktree test in temporary repos.


## 1.19.5 — 2026-11-30

### Added

- **Owner question notified.** A `Run: WAITING` stop whose message carries a `Needs you: <question>` line notifies
  the owner once per question (kind `ASK`). `at doctor` warns when a repo has a run state and no notify command.
  Set one with `git config agents.notifyCommand '<command>'` (or `AGENTS_NOTIFY_CMD`); it gets the title as `$1`
  and the body on stdin.
- **Status without a model turn.** `at task status [<id>...]` prints one line per run: committed/total, current
  row, last `Note:`, last stop. `at run-guard status --line` feeds the seed status line. `at init` never
  overwrites an existing `.claude/statusline.sh`; to add the row by hand, read `session_id` from the status-line
  input and print the output of `at run-guard status --line --session "$session_id"` as an extra line when the
  marker `${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/agents-template/run-guard}/$session_id`
  exists (see `plugins/agents-core/seed/statusline.sh`).
- **Context hand-off without a supervisor.** `agents.contextBudget` (git config, default 150000 tokens, `0` turns
  it off) is checked after each `git commit` of an armed, unsupervised session. Past it, the session is told to
  finish the phase, write `Note: handoff:` and end on `Run: HANDOFF`; a new phase brief is refused until a
  re-arm. The stop is let through and the owner is notified to start a fresh session. The `--watch` watcher never
  resumes a hand-off.
- **Reports saved by the hook.** A subagent reply that ends its status block with `Report: <path>` is written
  byte for byte to that new `.md` under `docs/tasks_manager/_runs/` or `docs/_plans/_runs/`; the orchestrator no
  longer retypes reports.
- **Long jobs and shared resources.** execute-plan writes a `Schedule:` line before a batch of long jobs and takes
  a shared resource with `at lease run <res> --ttl <minutes> -- <cmd>`, retrying only on exit 3.
- A docs-only phase gets one reviewer.

### Fixed

- `at task status` and `at run-guard status` strip control bytes from session-written text, and ignore a marker
  `state` path outside the repo or its worktrees.

## 1.18.1 — 2026-11-27

### Fixed

- `at sup land` on a git without `merge-tree --write-tree` (before 2.38) lands only a branch that sits on the tip
  of the default branch and refuses anything else before it touches the checkout; the old fallback could delete
  a file the hub ignores. It stages only the merge result and the ledger pages (never `git add -A`), refuses an
  edit hidden by `assume-unchanged`, no longer fails on a file name that is not UTF-8, and a rerun that only
  cleans up skips the guard.
- The watcher switches a profile to headless workers also when a background start is refused for an untrusted
  `--add-dir` folder. A `local` file at the hub root, or under the hub's `.claude/` or `.git/`, is linked without
  `--add-dir`. A wake finds the hub from the worktree.
- `at sup accept-tip` refuses while a started task that is not landed holds the repo (a closed pack accepts).
  `at sup ready` reports a `Repos` word that the repo registry does not have.
- The supervisor escalates a question about work the task requires or an action the harness refused, and no
  longer answers it with "skip".

## 1.18.0 — 2026-11-27

### Added

- **Supervisor packs across repos.** `at sup pack … --branch <slug>=<branch>` records one branch per sibling
  repo; `start-pack` makes one worktree per repo beside its checkout and every worker gets a `.local/repos.map`
  that points at them. A landing writes the sibling commit range into the hub commit and moves the pack's tip;
  `done` and `close-pack` check the tips, and `at sup accept-tip <pack> <slug>` takes a branch head the owner
  moved by hand. `Blocked by` rows order the tasks of a pack. `at sup ready --pack <name>` checks a whole pack
  (task files, repos, shared `Files:` entries, edges, resources) and `start-pack` refuses on the same lines;
  `Files:` entries may be `<slug>:path`. Profile key `local` links hub paths that git ignores into each task
  worktree, and a worker session is started with `--add-dir` for them.
- **`agents-tasks:prepare-pack`**: makes the tasks of a pack ready for `at sup start-pack`.
- `at sup land` computes the merge first (`git merge-tree`, git 2.38 or newer; older git falls back to the
  branch diff) and refuses before it touches the checkout when the merge conflicts, when it would write on or
  under something the hub holds untracked, or when the branch stops ignoring a file the hub holds. A file
  already in `kept/<ID>` is never replaced.

## 1.17.0 — 2026-11-26

### Added

- **`at lease`**: host-wide single-holder leases on shared resources (`take`, `release`, `list`, `clear`,
  `run`), under `~/.local/state/agents-template/leases/`. A lease is `held`, `overdue` (TTL passed,
  holder alive), `owed` (holder gone, restore flag set) or free; a reused pid counts as a dead holder.
  `clear` is for the owner's own shell.

- **`at sup`: a supervisor for several task sessions on one host.** One profile per scope, state under
  `~/.local/state/agents-template/sup/<profile>/`. The parts are code, not prompts:
  - `worktree|land|ready <ID>`: one hub worktree and branch per task, a squash landing on the default
    branch under the `hub-ledger` lease (the branch tip stays at `refs/archive/task/<ID>`, ignored
    files are kept), and the readiness check of a task file.
  - `pack`, `start-pack`, `pause-pack`, `close-pack`, `order`, `cap`, `start-worker`, `stop-worker`:
    packs of tasks and one worker session per task, under a session cap. Config key `worker_mode`:
    `bg` needs the hub opened once so the workspace is trusted, `headless` needs nothing; the
    watcher switches to `headless` by itself when a background start is refused for that reason.
  - `ask`, `need`, `release`, `inbox` for a worker; `answer`, `grant`, `deny`, `escalate`, `queue`,
    `task`, `instruct` for the supervisor and the owner. The supervisor answers only inside the task's
    `Authorised` and `Defaults` lines and escalates the rest; the owner is told with `at notify`. A worker that asks ends its turn with `WAITING supervisor: <id>`;
    the run guard lets it stop and the watchdog does not restart it.
  - `watch start|stop|status|once`: a detached watcher with no model in it. It finds dead workers and
    overdue leases, wakes a worker that has an answer, starts the next task, lands a closed-out task
    and starts a tick when a question or a resource request needs judgement. Trouble (a dead worker
    after two restarts, a refused start or landing, an owed lease) goes to the owner's queue and
    `at notify` without a tick. `--no-tick` runs without the model.
  - `init`, `tick`, `chat`, `board`: the supervisor session itself. A tick is one fresh headless turn
    over the unhandled events; the chat is the owner's interactive session. Both run under
    `hooks/sup-guard.sh`, a PreToolUse guard with exact argv tables and a tool allow-list, because the
    supervisor runs with permissions bypassed. It may run `at sup …` and `at lease list` and nothing
    else; its settings and agent files live under the profile's state directory, not in the hub.
    Commands that only the owner may give need the chat's token or the owner's own shell. Workers
    share the owner's uid, so none of this is a fence against a worker.
  - `op <resource> <script>`: an operator script from the profile, run under the resource's lease.
  - `status`, `done <pack>`, `measure`: the digest, the done check and the trial numbers.
- **`agents-tasks:supervise`**: sets a profile up in a hub and names what the supervisor may decide.
### Fixed

- `at reserve` keeps a host-wide high-water mark per repo (git common dir) and prefix, so two worktrees
  of one repo no longer reserve the same ID while the state directory is writable; without one it
  works as before, per checkout.

## 1.16.0 — 2026-11-26

### Changed

- **Test scope per role in `agents-core:execute-plan`.** An implementer and a fix round run the brief's
  checks and the tests of the files they touched, never the whole suite. The orchestrator runs the
  full suite once per phase, before the commit. A usage profile of 16 days counted about five full
  runs per phase.
- **Long commands stay out of subagents.** A subagent does not start a command it expects to run
  longer than two minutes; it names the command and the orchestrator runs it. The harness moves a
  subagent's foreground command to the background after 180 seconds, and the subagent then rarely
  learns that it ended.
- `TaskStop` left the `implementer` agent's tool list; it fails in subagents.
- The repository's own suite runs its steps side by side, and a release runs it once, not four
  times: about 2 minutes where a release took about 25.
- **The peer review stamp follows the diff.** It is keyed on the branch diff against the protected
  branch (`git patch-id --verbatim`), so a rebase, a squash or a merge of the base keeps it, and any
  content or whitespace change loses it. Old per-commit stamps still count.

## 1.15.1 — 2026-11-26

### Fixed

- **`agents-core:unattended-run` now hands off.** After the mark it loads
  `agents-core:execute-plan` before any phase starts, and says so at the start of step 5. In the first real
  run of 1.15.0 the session started the work straight from the readiness check: the run guard was
  never armed and the run state was written from memory.

## 1.15.0 — 2026-11-26

### Added

- **Run guard.** `agents-core:execute-plan` arms it when it opens or resumes a run
  (`at run-guard arm <TASK-ID>...`). Until the guarded tasks are archived, a new Stop hook
  (`run-guard.sh`) lets that session end a turn only on `Run: WAITING <job>` or
  `Run: BLOCKED <decision>`; a phase summary is sent back to the first open row. It is keyed by
  session id, removes itself when nothing is open, and gives way after five sent-backs in a row.
  `at run-guard status | disarm`. Claude Code only: Codex exposes no session id, so `arm` exits 3.
- `agents-core:unattended-run`: a readiness check before a run that nobody will watch, the
  `Execution: unattended` mark, an `### Unattended run` section holding what the owner authorised,
  and the rule during the run: decide inside that scope and log it, park the rest, keep going.
- `Decision:` lines in `state.md`: a choice the agent made where it would have asked the owner.
  `at task run-state check` accepts them and `agents-tasks:complete-task` copies them into the
  completion summary next to the `Ruling:` lines.
- `agents-core:execute-parallel`: independent phases (`After:` lines) or child tasks run as up to
  three lanes, each in its own worktree; lanes are merged one at a time with the checks after each
  merge, and every integrated wave is reviewed. `agents-core:execute-plan` routes to it.
- `agents-core:ask`: one format for a question to the user (context, options with consequences,
  what it affects, recommendation, what happens with no answer), as an interactive menu where the
  harness has one. Called by the user, it re-asks every open question that way.
- `at notify <title>`: runs the owner's own program (`git config agents.notifyCommand '<cmd>'` or
  `AGENTS_NOTIFY_CMD`) without a shell, title as the last argument, body on stdin; with
  `--event KEY --session ID` once per event.
  The run guard calls it when a guarded run is blocked, gives up, ends on an empty message or
  finishes. Nothing is sent when no command is set.
- Run guard status file and compaction reminder: every let-through stop writes
  `<session id>.status` (kind, text, permission mode), and a new SessionStart hook
  (`run-guard-remind.sh`) prints the open tasks and the first open row after a compaction or resume.
- Morning report: `at task report <TASK-ID>... [--since <rev>]` writes
  `docs/tasks_manager/_reports/<date>-<TASK-ID>.md` from the run ledger: phases, recorded commits,
  every `Decision:`, `Ruling:` and `Note: parked` line, and what needs the owner first.
- Watchdog and heartbeat: `at run-guard arm --watch` starts a detached watcher that restarts a dead
  session with `claude --resume` within recorded caps (`--max-resumes`, `--budget-usd`), only for a
  task with `Watch: on`, never in `bypassPermissions` without `--allow-bypass` and an `allow bypass`
  line. It notifies when it restarts, gives up or finds the run idle (`--idle`), and stops at `--until`.
  Heartbeat: while `agents-core:execute-plan` waits on a background job in an interactive session it
  schedules a wakeup every 30 minutes and checks that the job is still alive.
- Driver marks: `at task run` orders phases by `After:`, sets a failed phase aside and parks only its
  dependants (the failed row too in an unattended task), takes `--at-review-cap park|continue`
  (`continue` only in an unattended task, never with a critical finding),
  commits only the reviewed tree, and exits `4` when it finished with parked rows.
- Driver lanes: `at task run --lanes N` (1-3) runs phases whose `Files:` fences do not overlap in
  separate worktrees; each wave is merged by recorded SHA, checked and reviewed as one transaction.
- Live suite: `bash scripts/tests/test-unattended-live.sh [E1 ...]` runs unattended-run scenarios
  against the real Claude Code CLI. By hand only: it spends tokens and is not part of `run-all.sh`.
- `agents-core:unattended-run` step 3 always asks four things, each with a recommended default: the
  review-cap rule, the lane cap, what to do on a model refusal, and what to do when another session
  holds a shared resource. Step 4 records them in the `### Unattended run` section.
- Task convention: `Execution` takes `orchestrated`, `parallel` and `unattended`, comma-separated; a
  phase states `After:` when it does not need the phase before it.

## 1.14.0 — 2026-11-25

### Changed

- Every Codex dispatch (`at peer run`, `at task run --harness codex`) runs on `gpt-6-sol` unless a
  model is set, and always under OpenAI's Daybreak Blue cyber access program
  (`--cyber-access-program daybreak_blue`). With `daybreak = true` in the Codex config, the earlier
  headless pin `gpt-6-astra` failed before it started, because that model has no Blue. The account
  needs Daybreak access. `at peer status`, the saved reply's `Peer:` line and the task-run label name
  the model and the program.
- Seed `AGENTS.md`: an authorized security task the main model refuses or flags goes to
  `at task run <TASK-ID> --harness codex`.
- The release check expects Codex CLI 0.172.0.
- The seed `.claude/settings.json` sets `"autoCompactWindow": 300000`: Claude Code compacts near 300k
  tokens. `at init` adds it only to a repo that has no value of its own. A number in
  `.claude/settings.local.json`, `CLAUDE_CODE_AUTO_COMPACT_WINDOW` or `/autocompact` overrides it.
- `at task run --mode auto` picks large for a `Repos` row only when it names more than one repo, as
  the skill says. A single repo or `N/A` sent every such task through the large pipeline.
- `at task run` flushes each progress line, so a run logged to a file shows where it is.

### Fixed

- A role card sent to Codex or `claude -p` carried `${CLAUDE_PLUGIN_ROOT}` unexpanded, so the agent
  could not open the skill files the card names. `card_body` now puts in the plugin path.
- `at peer enable codex:<model>::<effort>` (one colon too many) stored the effort as `:<effort>`,
  which every later call passed to Codex. A peer entry with more than three fields is now refused.

- The sensitive-path guard had gaps, found by a Codex peer security review of the hook.
  - Shell writes were not guarded at all. `block-dangerous-bash.sh` now blocks an output redirect,
    `tee`, the destination of `cp`/`mv`/`install` (also `-t DIR`, and a protected name copied into
    `.`), `install -d`, and `sed -i`/`--in-place` when the target is under `.creds/` or is a `.env`
    file (`.env`, `.env.<x>`, `.envrc`, `<name>.env`, as the file-tool guard). Wrappers such as
    `sudo`, `env`, `xargs`, `timeout` and `nice` and keywords such as `if`, `then` and `do` do not
    hide the command. Reading stays allowed, and so does writing a scaffold (`.env.example`).
  - `block-write-sensitive.sh` now blocks `credentials.json`, `secrets.yaml` and the like (a
    sensitive name with a config-file extension), any `*.env` file, `.envrc`, `id_ecdsa`, `id_dsa`
    and `*.pfx`.
  - A path that reaches a protected directory through a symlink is blocked (needs GNU `realpath`).
  - The shell rule tokenizes the command the way the shell does, so text a command only carries is
    not a write: a quoted commit message (also multi-line, also the `"$(cat <<'EOF' ... )"` form), a
    heredoc body, a comment. A quoted target (`> ".creds/x"`, `cp x 'my dir/.env'`) still is.
    `$( )`, backticks and `<( )`/`>( )` are checked as commands of their own, brace expansion is
    expanded, `..` is resolved, and `>` inside `[[ ]]` or `(( ))` is not a redirect.

## 1.13.1 — 2026-11-21

### Fixed

- `at design stale` reads square brackets in a `code_paths` entry as part of a folder name. A route
  folder such as `app/[jobId]/**` was read as a character class and never matched, so the leaf was
  reported as current.

## 1.13.0 — 2026-11-21

### Added

- `at design stale` lists every implemented design leaf whose `code_paths` hold a file that changed
  since the leaf's `verified` commit. It reads the product checkouts from `.local/repos.map` and the
  path prefixes from the tree's root `README.md`. On the pilot tree it named 29 of 116 leaves after
  one product merge.

## 1.12.2 — 2026-11-20

### Fixed

- `at explore --dir <path> ...` was rejected as an unknown argument; the option now reaches the ledger
  script.

## 1.12.1 — 2026-11-20

### Fixed

- `at design sync`: a module summary in a generated index is the first sentence of the README's first
  paragraph. It was cut at the first line break, so a wrapped sentence lost its end.
- The 1.12.0 section of this file was still titled Unreleased in the `v1.12.0` tag.

## 1.12.0 — 2026-11-20

### Added

- Design trees: `docs/resources/<area>/design/` is the source of truth for how a product works and
  why. One leaf per feature, grouped in modules, each with frontmatter (`summary`, `status`,
  `verified`), fixed sections and an append-only Decisions table. The format is
  `agents-tasks:knowledge-base` `references/design-convention.md`; the new skill
  `agents-tasks:design-doc` writes, refreshes, splits and converts leaves. Piloted on a 151-file
  tree converted from 26 feature contracts.
- `at design sync` writes the generated index and open-task blocks in design `README.md` files;
  `at design check` fails on a missing or invalid leaf header, a leaf over 500 lines, a broken
  relative link, an invalid Decisions table, an unindexed leaf, a stale generated block, and an
  open task whose `Spec refs` names a design path that does not exist. `at ledger sync`,
  `at ledger check` and `at doctor` include the design trees when a repository has one.
- Write-time simplicity rules, adapted from Ponytail 5: the seed `AGENTS.md` Build pass and the
  `implementer` agent now list where a change must reach and take the first option that works
  (nothing, existing repo code, standard library or platform, installed dependency, one line, new
  code). A test is owed only for logic that can break; a trivial change gets none. Status blocks end
  with `## Not checked:`.
- Review rules: a finding needs a concrete case, a split is by job and never by line count, and a
  `simplicity:` comment that names its ceiling is a decision. `agents-core:simplicity-review` gains
  the `split` tag.
- `agents-tasks:exploratory-test`: agents test a running product end to end against its design tree.
  One leaf statement per scenario, a replay of every mismatch, a clean-context refuter that tries to
  explain it away, and a fingerprint so a finding is filed once, as an inbox idea. `at explore`
  keeps the coverage ledger (`build`, `next`, `record`) and the fingerprints (`fingerprint`,
  `known`). The repo provides the harness; `references/harness.md` says what it must do. Piloted on
  45 cells of one product: five findings filed, all five accepted as bugs by the owner.
- A task that changes behaviour names the design leaf in `Spec refs`; `agents-tasks:complete-task`
  brings the leaf up to date before closeout.

### Changed

- Release checks expect Codex CLI 0.171.0 (was 0.169.0); CI tests 0.147.0 and 0.171.0.

## 1.11.0 — 2026-11-19

### Added

- Review rounds have at least two independent reviewers with different focus
  (`agents-core:subagent-protocol` §"Review round"). Small-mode `execute-plan` gets a second
  per-phase reviewer (tests and failure paths) and a two-reviewer final review; the peer joins every
  final review and every `verify-task` run, and an unavailable peer is named to the owner.
- Re-reviews are bounded. A new finding outside the fixed ones joins the fix loop only when it is a
  `[C]` finding on a realistic input or an unmet acceptance criterion. In a `required` checkout, peer
  re-runs for the push stamp review the fix diff only, add no fix rounds, and count every run (at
  most two after the first per push). At the cap with an unstamped `HEAD` or an open `[C]` finding,
  the agent stops and reports to the owner (`peer-check.md` §"Push stamp in a required checkout").
  Measured on a scratch project: 4 fix commits and 5 peer runs before, 1 and 2 after.
- The pre-push stamp check accepts commits that change only `docs/tasks_manager/` on top of a
  stamped commit, so run state and rulings committed after the review do not block the push.
- Review round shape: one reviewer checks the spec and acceptance criteria, one hunts for what
  breaks. An A/B run (6 seeded cases, 72 reviews) showed two attackers find 56% of spec-only bugs,
  a spec reviewer plus an attacker 100%.

- `at peer enable <cli> --required` stores `agents.peerRequired`; `at peer disable` clears it and `at peer status`
  prints `required`. With it, exit 3 (peer unavailable) also prints a `BLOCKED` line and a gate must stop: "an
  unavailable peer never blocks" holds only when the checkout did not opt in.
- Pre-push stamp: `at peer run --role reviewer` records the reviewed `HEAD` under
  `<git-common-dir>/agents/peer-reviewed/<sha>` on exit 0. `block-dangerous-git.sh` denies a feature-branch push whose
  commit has no stamp when `agents.peerRequired` is true, naming the command to run. Tag pushes, branch deletes,
  protected-branch and force-push rules are unchanged.
- Run state takes an optional `code_repo` (`at task run-state init --code-repo`) and
  `at task run-state check <ID> --final` fails a run with a committed phase and no `final-review-peer.md` when the
  peer is required in that checkout. `execute-plan` runs the final peer review with cwd = the code checkout at every
  rung that ends with code commits, not only large mode.
- Consequence checklist (callers of changed contracts, reused-helper behaviour, newly reachable paths, sibling paths
  of the invariant, failure-path logging and persistence, the input that fails each new test) in the reviewer's
  Stage 2, the final-review brief and the `at task run` final prompt, answered in `## Evidence`.
- Large-mode final reviewer 2 is unanchored: goal sentence, diff range and checklist only, no plan, design or rulings.
- Review-escapes log convention in `agents-tasks:knowledge-base` and an escape-ratchet rule in
  `agents-core:subagent-protocol`.

### Known limits

- The `at task run` driver still runs one reviewer per small-mode phase and no small-mode final
  review 2; the skill's two-reviewer rule applies to the manual path.
- The scripted `at task run` driver does not dispatch the peer, run `--final`, or give final reviewer 2 the
  unanchored brief.
- After a `cd` to a path the push hook cannot resolve, the required-review check reads the original checkout's
  config.

### Changed

- `at peer run` counts `[P1]`/`[P2]`/`[P3]` findings (bold or plain) as critical/important/minor next to
  `[C]/[I]/[M]`, shared with `at task run`. A `## Findings: N (...)` header that disagrees with the parsed lines is
  reported as the header count plus `, count mismatch`, not 0.
- `execute-plan` step 0 security surface adds error handling and logging of user or target data, persistence of
  reports or evidence, and redaction; `security-auditor` checks failure-path data exposure.
- A design line or `Ruling:` that accepts losing data or evidence, or a "known gap" on the changed path, needs the
  owner's ruling in chat; `plan-critic` flags it as blocking.

## 1.10.0 — 2026-11-18

### Changed

- `at task size` measures fixtures as their own kind (data files, and non-code files under `fixtures/`, `testdata/`,
  `mocks/`, `__mocks__/` or `__snapshots__/`, wherever they sit). Co-located tests (`foo.test.ts`, `foo.spec.tsx`,
  `x_test.go`) now count as test. It flags a fixture of 500 lines or more, and a phase whose test+fixture net is at
  least 300 and over 2x its code net. The Total line gains `Fixture net`.
- Reviewer, execute-plan briefs and the `Shape:` convention review those flags and
  judge test redundancy: one behaviour asserted at several layers, near-duplicate cases, fixtures that
  copy derived data.
- Implementers write a `## Test plan` first (behaviour -> lowest layer -> test names; fixtures with size, one of 500 lines or more needs a reason): `at task brief` Report contract, the implementer prompt and briefs. Reviewers check every test maps to a row, and an unjustified fixture or test-ratio flag is critical (fails the review), stricter than a code flag since bulk data growth has no logic to review. `at task run` prompts, `execute-plan` and the implementer report shape carry the same rules. The final review adds one cross-phase pass for duplicated tests and fixtures. `agents-core:tdd` starts the red step from the behaviour list.
- Seed `AGENTS.md` gains a "Lean tests" principle; `agents-core:tdd` points at it. `at init` never
  overwrites `AGENTS.md`: downstream repos adopt the bullet through `agents-core:setup-project`.
- Release checks expect Codex CLI 0.169.0 (was 0.167.0); CI tests 0.147.0 and 0.169.0.

## 1.9.2 — 2026-11-16

### Fixed

- Empty plugin-inventory tests use a controlled CLI stub, so they exercise the same behavior on
  development machines and CI runners where Claude Code is not installed.

## 1.9.1 — 2026-11-16

### Fixed

- Task-run test repositories now configure their own Git author identity, including commits made
  by driver subprocesses. CI verifies the suite without global or system Git configuration.

## 1.9.0 — 2026-11-16

### Added

- `agents-extras:sync`: explicitly reconcile Claude and Codex memories for the current repository
  into shared local context, with preview, source provenance, conflict resolution, and project
  startup pointers. Native memory stores remain intact; global preferences are excluded.

### Changed

- Agents may invoke `agents-tasks:complete-task` automatically after authorized implementation and
  verification. `agents-core:execute-plan` now hands off to closeout before advancing an authorized
  task chain. Closure still requires acceptance evidence, required checks, ledger validation, and
  a closeout commit; explicit human acceptance gates remain in effect.
- The seed operating contract includes automatic verified closeout. Existing repositories can
  adopt it through `agents-core:setup-project` after updating plugins and restarting.

## 1.8.2 — 2026-11-15

### Fixed

- The implementer subagent allows `TaskStop`, so it can stop background commands started with Bash.

## 1.8.1 — 2026-11-14

### Changed

- Every Codex process the template starts (`at task run --harness codex` implementers and reviewers,
  `at peer run`) now runs with `--yolo`, which turns off Codex's sandbox and approval prompts.
  A headless run cannot answer an approval prompt, so the sandbox kept blocking real work. Reviewers
  and peers are now read-only by prompt alone: the reviewer prompts already carry a scope fence, and
  `at peer run` puts one at the top of every brief.
- The seed `.claude/settings.json` no longer denies `Read(./.creds/**)`, and `at init` removes that
  rule from a repo seeded earlier. A deny rule cannot be overridden, so it blocked every session
  from reading a credential the task needs, which the seed `AGENTS.md` permits ("read one only when
  the task needs it, never echo or commit a value"). `Edit(./.creds/**)` stays denied, and the hooks
  still refuse to write, stage or commit anything under `.creds/`. A repo that wants reads blocked
  puts the rule in `.claude/settings.local.json`, which `at init` never touches.

## 1.8.0 — 2026-11-10

Seven fixes taken from how the downstream repos actually use the template: a survey of their
ledgers, their `at doctor` output and their session transcripts. Plus two new opt-in capabilities:
a read-only second opinion from the other agent CLI, and UI add-ons a repository switches on for
itself.

### Fixed

- `block-dangerous-git` hook: the staging guards read only the `git add` segments of a command, and
  heredoc bodies are skipped. A later `git commit -m "drop the -f flag"`, a heredoc commit message
  containing `rm -f`, or a `grep` for the flag text is no longer refused as a forced add.
- `at init` merges the seed `permissions.ask` rules like it merges `permissions.deny`. The 1.7.0
  rules for the protected-push marker and `gh pr merge` never reached a repo seeded earlier, so its
  protected push had no second confirmation. Run `at init` once in each such repo.

### Added

- `at doctor` names every seed `deny` / `ask` rule a repo's `.claude/settings.json` lacks.
- `at ledger rotate-log --all` rotates every execution log over the 200-line limit, and
  `at ledger sync` does that first. `at ledger check` never writes. The first sync in a repo with
  many long logs moves them all into `docs/tasks_manager/_logs/` in one diff.
- `at doctor --drift` and a `SessionStart` hook (`session-drift.sh`) that runs it: a session started
  in a repo behind the plugin seed says so in one line. Silent when the repo is current or was never
  seeded. Codex users review and trust the new hook under `/hooks`.
- `at ledger check` warns, without failing, when the backlog decays: more than 20 untriaged inbox
  ideas or one older than 30 days that no roadmap horizon holds; more than 5 tasks `in_progress`;
  `in_progress` tasks not updated for 30 days. Each warning names the skill that clears it.

- Peer check: `at peer enable <claude|codex>[:<model>[:<effort>]]` opts one checkout in (local git config
  `agents.peers`, never committed), and `at peer run --role reviewer|plan-critic|security-auditor
  --brief F --out F` asks the other agent CLI for a read-only review: Codex from a Claude Code
  session, Claude from a Codex session. The caller picks the peer's model and reasoning effort per
  call with `--model` / `--effort`. `agents-core:execute-plan` (architecture and final review of
  a large run), `agents-tasks:verify-task` and `agents-core:planning-workflow` use it when it is
  enabled, next to the native reviewers; an unavailable peer (exit 3) never blocks. The peer's
  provider receives the code it reads, so nothing is enabled by default. `at doctor` reports the
  listed CLIs. From Codex the call needs network access outside the default sandbox.
- Optional add-ons: `at addon enable browser|shadcn` switches a tool on for one repository, and
  `at addon list|status|disable` manage it. `browser` is ChromeDevTools/chrome-devtools-mcp (the
  agent sees the rendered page in a headless Chrome; usage statistics off), `shadcn` is the shadcn
  MCP server for React + Tailwind repos. Each is an MCP server from its upstream, pinned and started
  with `npx`, never copied in. A non-interactive `codex exec` run needs the server's tools
  pre-approved by hand (see the README). `enable` commits the choice in `.mcp.json`, enables `agents-extras` in
  `.claude/settings.json`, and registers the server for Codex in the checkout's git-ignored
  `.codex/config.toml`. `at doctor` reports enabled add-ons; `agents-extras:frontend-design` and
  `agents-extras:ui-design-review` use the tools when a session has them, and the seed routing
  table gains a UI row.
- `at task run --effort <level>` and `--strong-effort <level>`: reasoning effort for implementers,
  and for reviewers plus the fix round after two failed ones, next to `--model` / `--strong-model`.
  The execution-log headings record the model and effort a run set.
- Dispatch guidance names a reasoning effort next to the model class: the model-selection table in
  `agents-core:subagent-protocol`, the `Model hint:` lines of the `agents-core:execute-plan` briefs,
  and the Claude Code and Codex runtime references. The dispatching session sets both per spawn.

### Changed

- `at doctor` prints a ledger warning repeated across four or more tasks as one line with a count
  and three examples.
- `block-dangerous-git` hook: a bare `git push` after `cd <literal path>` or `pushd <literal path>`
  is resolved against that checkout instead of refused; a directory change the hook cannot follow is
  still refused. The protected-branch list comes from the repository being pushed.
- Seed `AGENTS.md`: Frame now has the agent state its assumptions, present competing readings of a
  request and name a simpler way before building; the surgical-diff principle adds "match the
  existing style" and "report unrelated problems, do not fix them unasked"; "Simplicity first" bars
  unrequested features, options, abstractions and error handling. Ideas taken from
  `multica-ai/andrej-karpathy-skills`; an existing repo adopts them through
  `agents-core:setup-project`.
- Repository tooling: CI runs the task size gate tests; the live Codex gate in CI and in
  `scripts/release.sh` moves from 0.155.1 to 0.167.0 (0.147.0 stays the minimum);
  `scripts/tests/run-all.sh` runs the two-minute half of the release test only when a release file
  differs from `HEAD`, and `release.sh` always runs it; `scripts/check-addon-pins.sh` compares the
  add-on pins with npm and `release.sh` prints its result without blocking. The `at migrate` code
  moved from `lib/at.py` into `lib/migrate.py`, with no change in behaviour. The two executed plans
  under `docs/plans/` are removed; they stay in git history.

## 1.7.0 — 2026-09-25

Agents may push feature branches and open PRs. A push to a protected branch needs two confirmations
from the user.

### Changed

- `block-dangerous-git` hook: `git push` is no longer refused in every form. It allows a push to a
  feature branch. It refuses force pushes (`-f`, `--force*`, `+refspec`) and a push that reaches a
  protected branch (`main`, `master`, `develop`, or `git config agents.protectedBranches`, globs
  allowed) or whose target it cannot resolve. A protected push passes only with
  `git -c agents.allowProtectedPush=<branch>`, which the agent adds after an explicit yes in chat.
- Seed `settings.json` adds `ask` rules for that marker and for `gh pr merge`, so the harness prompts
  the user a second time, even in auto mode. Codex has no equivalent rule; there the hook and the chat
  confirmation are the gate. Existing repos copy the `permissions.ask` block into
  `.claude/settings.json`.
- `agents-core:git-discipline`, the autonomy ladder and the seed `AGENTS.md` describe the new rule.
- CI and releases validate against current Codex `0.155.1` (minimum stays `0.147.0`).

## 1.6.0 — 2026-09-18

Size is measured at every review point. A five-round fix loop on a downstream task had turned a
386-line component into 680 lines with 13 new state primitives; every finding was right and every
fix added a guard, and nothing in the loop looked at the total until the human read the PR diffstat.

### Added

- `at task size <TASK-ID> --phase N [--fix R] | --final` (agents-core `lib/task_size.py`): lines per
  file before and after, code/test split, a `Flagged:` line (code file +40 lines and +25 %, new code
  file ≥ 120 lines, phase code net ≥ 300) and, for a fix round, what that round alone changed.
  Writes `phase-N/size.md`, `phase-N/size-fix-R.md` or the run's `size.md`; prints the phase's
  `Shape:` line when the task file has one.
- `agents-core:execute-plan` structural-round rule: when fix rounds 1 and 2 each grew the same code
  file, round 3 restructures instead of adding a third guard; if it still grows, the phase blocks and
  the user decides. `at task run` implements it.
- `reviewer` card `Stage: simplicity` (delete / shrink / reuse / yagni findings; fails on an
  unjustified flagged file or a code net over the plan's `Shape:`). The final whole-task review
  dispatches it as a third reviewer in large mode and folds it into the single reviewer in small mode.
- Optional `Shape:` line under a phase heading (`agents-tasks:task-ledger` todo convention) stating
  the size the phase should end at; the spec reviewer checks it like a checklist item.
- Final validation logs the run's size and a `Note: PR size … split candidate` line at code net ≥ 600
  or ≥ 15 files, so the size is seen before a PR exists.

### Changed

- Quality reviewers and re-reviews receive the size table; unexplained growth is a finding and a
  file that grew in a phase meant to shrink it is critical. The fix-round prompt prefers
  restructuring or deleting over adding a flag, ref, effect, lock or retry.
- Phase commits carry a `size:` line under `Checks:`; execution-log entries carry the size.
- `agents-tasks:add-task`: a second independent report against an open task becomes a second task,
  not another phase. `agents-tasks:verify-task` reports the size table in `Scope:`.
- `agents-core:planning-workflow` and the `plan-critic` card ask for an expected shape per phase.

## 1.5.1 — 2026-09-17

- Seed `statusline.sh` shows absolute context tokens next to the percentage, e.g.
  `ctx 10% (96k/1M)`, also when a GSD status line renders line 1. Existing downstream repos keep
  their copy (`at init` never overwrites it); copy the new seed file to adopt it.

## 1.5.0 — 2026-09-15

The simplicity release (`docs/meta/2026-09-15-simplicity-audit.md`): the skills now do the simplest
plan that works and climb to the heavy machinery on a trigger instead of starting there.

### Removed

Five skills whose job another one already covered. `at doctor` warns while a downstream `AGENTS.md`
still routes to one; `agents-core:setup-project` references/adopting-updates.md §"Removed skill ids"
has the mapping.

| Old id | Use instead |
|---|---|
| `agents-core:grill-me` | `agents-core:grilling` |
| `agents-extras:grill-with-docs` | `agents-core:grilling` + `agents-extras:domain-modeling` |
| `agents-core:research` | a `researcher` dispatch (`agents-core:subagent-protocol` §"Research dispatch") |
| `agents-core:task-spec-workflow` | `agents-tasks:add-task` step 4b (references/spec-sections.md) |
| `agents-tasks:prd-to-plan` | `agents-core:planning-workflow` step 7 "From a PRD" |

### Changed

- `agents-core:execute-plan` picks a rung. **Small** (default: ≤ 2 phases, ≤ ~10 files, no trigger):
  the orchestrator implements each phase itself, one read-only `reviewer` with `Stage: both` judges
  the phase checklist first, one final reviewer only for a two-phase task. **Large** (≥ 3 phases, a
  security surface, migration, public contract, multi-repo scope, a `### Design` section or external
  `Spec refs`, `Execution: orchestrated`, or a small run that blows its context): the unchanged
  pipeline. A run never de-escalates. `state.md` carries `mode:` / `mode_reason:`; `phase-N/review.md`
  holds the single review. The inline runtime is small mode and no longer stops to ask about a rerun.
- Task files have a required core (Task ID, Type, Area, Created, Updated, Status, Priority, Source,
  title, brief, phases, acceptance criteria); everything else is optional and added when first
  needed. `add-task` writes no execution-log, harvest or summary placeholders and prefers one phase.
  The pre-implementation gate is a ≤ 3-line current-state note for a trivial task. Repo registry and
  spec lifecycle moved to `task-ledger/references/repos-and-autonomy.md` and `spec-lifecycle.md`.
- Plan critique: the score decides; no minimum rounds, no "surface at least one gap" rule.
- Seed `AGENTS.md`: a one-sentence diff skips Frame and Critique; the two planning rows merged (a
  downstream table shows "1 row behind" once); caveman detail moved to adopting-updates; the
  anti-patterns section (all duplicates) removed. 153 → 138 lines.
- Skills hand off to a peer once and never describe it; task-ledger, setup-project, codebase-design
  and wayfinder lost their sibling lists. Repo `AGENTS.md` records the rule.
- `remind-archive-done-todo.sh` says REMINDER, not BLOCKED (it is PostToolUse and never blocked).

### Added

- `agents-tasks:simplify-task` (explicit-only): reduces an existing task to the smallest plan —
  keep / merge / cut / defer per item, brief-stated items protected, deferred work recorded — and
  rewrites the file only after showing the diff.
- `agents-tasks:verify-task` (report-only): re-runs the task's tests fresh, checks each criterion
  goal-backward (exists / substantive / wired), detects criteria that changed during the task from
  the file's git history, dispatches `spec-validator` and a `Stage: both` reviewer, and reports
  MET / NOT MET / UNVERIFIABLE per criterion with PASS / GAPS / HUMAN_NEEDED.
- `at task run --mode small|large|auto` (auto: large on ≥ 3 phases, `--security`, a `Repos` row, a
  `### Design` section or `Execution: orchestrated`).
- `at doctor` warning for removed skill ids (`REMOVED_SKILL_IDS`, append-only).

## 1.4.4 — 2026-09-15

### Changed

- `at task run` on Claude lets reviewers execute exactly the `--check` commands (`Bash(<cmd>)`
  allow rules under `dontAsk`) so they can confirm a test result instead of inferring it; edits stay
  disallowed and no other command is approved.

## 1.4.3 — 2026-09-15

Found by the first real run of the flow (a two-phase task driven by `at task run` against the
Claude CLI: both phases committed, final review green, $2.68).

### Fixed

- A phase was judged against the task-wide acceptance criteria: the spec reviewer failed phase 1
  for criteria that belonged to phase 2, the fix round pulled phase 2's work forward, and phase 2
  then burned three fix rounds on "implementer changed no files" before blocking. `at task brief`
  now states that the phase checklist is the whole scope and that the task-wide criteria are
  verified after the last phase; reviewer prompts and SKILL.md step 5.6 say the same; an empty
  phase diff is reviewed against the run's diff since `base_rev` instead of failing on principle.

### Added

- After a passing final review the driver ticks the task-wide acceptance criteria, logs the
  review in the execution log, and includes the task file in the closing run-state commit; the
  skill's step 7 does the same.

## 1.4.2 — 2026-09-15

### Fixed

- `at task run` built the `claude -p` command with the prompt after `--allowedTools` /
  `--disallowedTools`; both flags take a space-separated list, so the prompt was consumed as a tool
  name and the dispatch ran without one. The prompt now follows `-p` directly and tool lists are
  comma-joined. The test fake harness parses argv like the CLI so a misplaced positional fails the
  suite.

## 1.4.1 — 2026-09-15

### Fixed

- Reviewers are read-only on both harnesses (`reviewer` / `security-auditor` cards, `codex -s
  read-only`), so 1.4.0's "write the review to a report path" could never be honoured. The reply is
  now the report — verdict block first, evidence after, under 40 lines — and the orchestrator (or
  `at task run`) saves it to `review-<stage>.md`. Briefs, SKILL.md, run-state layout and
  subagent-protocol updated; Codex TOML regenerated.
- `at task run` on Claude ran implementers with `--permission-mode acceptEdits` only, so every Bash
  call (running the tests the brief asks for) was denied in `-p` mode. Implementers now get
  `--allowedTools Bash` (the plugin's dangerous-git/bash hooks still gate each command); reviewers
  run `dontAsk` with the edit tools disallowed.
- Two parallel Codex reviewers shared one `-o` output file and raced on it; the file is now unique
  per dispatch.

### Added

- `at task run`: `--timeout` (1800 s) kills a silent dispatch and marks the row `blocked`;
  `--budget-usd` (5) is passed to `claude -p` as `--max-budget-usd` and the reported cost is logged
  per dispatch and per phase (Codex: timeout only); a `lock` file in the run directory refuses a
  second concurrent driver (`--force-unlock` for a stale one); after each phase commit the driver
  runs the run-state and ledger checks (ledgers are synced before the commit); a status-less
  implementer reply is asked for once more, as the `SubagentStop` hook does for subagents. Seed
  `.gitignore` block ignores `_runs/*/lock`.
- CI now runs `test_task_brief.py` and `test_task_run.py`.

### Changed

- `agents-core:execute-plan` documents its limits: one checkout per run (multi-repo tasks are one
  run per repo), phases in order, and the trust boundary of an implementer with Bash approval (use
  worktree isolation for untrusted repositories). Step 9 runs `at ledger sync` before the phase
  commit so the regenerated ledgers ride in it.
- README lists the `at task` commands; the setup-project adopt-updates reference covers refreshing
  `.codex/agents/*.toml`, the `_runs/` ignore rules and trusting the new hook in Codex.

## 1.4.0 — 2026-09-15

### Added

- `at task brief <TASK-ID> --phase N` writes one phase of a task file — plus the task brief,
  acceptance criteria, related tests, specification, design and spec-ref paths, never the execution
  log or other phases — to `docs/tasks_manager/_runs/<TASK-ID>/phase-N/brief.md` as the sole context
  for an implementer subagent. `at task run-state init|check <TASK-ID>` writes and validates the
  `_runs/<TASK-ID>/state.md` resume map (one row per phase with status, review verdicts, commit SHA;
  `Ruling:` / `Interface:` / `Note:` lines). Both are stdlib scripts under the task-ledger skill,
  delegated like `at ledger`.
- `docs/tasks_manager/_runs/` is a governed directory: seeded by `at init --with-tasks`, listed in the
  task convention, committed with phase commits (only `diff.patch` is git-ignored), removed by
  `agents-tasks:complete-task` after its rulings are copied into the completion summary, and flagged by
  `at ledger check` when it outlives its task.
- `agents-core:execute-plan` ships five references: `run-state.md`, `briefs.md`, `runtime-claude.md`,
  `runtime-codex.md`, `inline-execution.md`.
- `at task run <TASK-ID>`: the scripted driver for that loop. One `claude -p` or `codex exec` process
  per implementer or reviewer dispatch (role card as system prompt, writable vs read-only fences,
  `--resume` for Claude fix rounds), the same `_runs/` files, a commit per phase, an optional
  `--check` command before and after each phase, `--security` for the auditor, `--dry-run`, and a
  strict clean-tree gate. It stops at the fix-loop cap (`blocked` row, exit 1) instead of adjudicating.
  Tested against a fake harness (`scripts/tests/test_task_run.py`).
- A `SubagentStop` hook (`require-subagent-status.sh`) sends `implementer`, `reviewer`,
  `security-auditor`, `spec-validator`, `plan-critic` and `researcher` subagents back once when their
  final message lacks the `## Status:` block; it never loops (`stop_hook_active`) and allows the stop
  when the message is unavailable. Same event, matcher and exit-2 semantics on Claude Code and Codex,
  so `hooks.codex.json` is generated unchanged. Codex users must trust the new hook in `/hooks`.

### Changed

- `agents-core:execute-plan` is now a thin orchestrator. It detects the runtime once (Claude Code
  subagents, Codex subagents, or inline), dispatches a fresh `implementer` per phase from a
  self-contained brief, packages the diff, runs a spec reviewer and a quality reviewer in parallel
  (plus `security-auditor` when the phase touches a security surface), caps the fix loop at three
  rounds before adjudicating with `Ruling:` lines, runs the checks and commits itself, and records
  every step in `_runs/<TASK-ID>/state.md` so a later session resumes from disk. Reports, diffs and
  reviews are files; the orchestrator's context holds paths and ≤ 20-line verdicts. The final review
  is one whole-task round with one fix wave. Inline execution remains available and is labelled
  "not independent".
- `agents-core:subagent-protocol` gains the artifacts-as-files rule, the fix-loop policy (resume
  twice, fresh strongest model, then rulings) and the `Stage: spec | quality | both` reviewer line.
- Agent cards: `implementer` never commits, stages or spawns subagents and writes its report to the
  brief's report path; `reviewer` honours `Stage:` and replies with a compressed verdict block
  (`## Verdict`, `## Findings: n (C/I/M)`, `## Report`); `security-auditor` and `spec-validator`
  take a report path. Codex TOML twins regenerated.

## 1.3.0 — 2026-09-12

### Added

- The [caveman](https://github.com/JuliusBrussee/caveman) skill ships as a companion, installed
  from its own marketplace rather than vendored. `at bootstrap` and `at update` install or refresh
  it on the machine for each harness they touch (Claude as the `caveman@caveman` plugin, Codex as a
  global skill through `npx skills add`), and the seed `.claude/settings.json` enables it, so a
  downstream repo picks it up on its next `at init` and Claude Code installs it at the next session
  start. `at doctor` now checks every plugin the seed enables and warns when `node`, which the
  caveman hooks need, is missing. The seed routing table gains a row for it, so existing repos see
  the drift and adopt it through `agents-core:setup-project`. `at init` writes a local
  `.caveman.json` with a null `defaultMode` (inherits the user config, default `full`), which the
  seed `.gitignore` block ignores and `at migrate --commit` never stages, so switching it to `off`
  is a per-checkout edit that cannot be committed and a machine-wide opt-out is still honoured. Terse mode
  is session-wide in Claude and per-session (`$caveman`) in Codex. The companion is optional: a
  missing `npx` or a failed install is reported and never fails `at bootstrap` or `at update`, and
  `at doctor --codex` reports whether the Codex skill landed.

### Changed

- CI and releases validate against current Codex `0.154.0` (minimum stays `0.147.0`).

### Fixed

- `at` finds the installed `agents-tasks` seed through the cache next to its own plugin root, so
  `at init --with-tasks` works when the harness cache is not under `$HOME` (`CLAUDE_CONFIG_DIR`,
  `CODEX_HOME`).

## 1.2.1 — 2026-09-02

### Fixed

- Codex now receives generated `agents/openai.yaml` policy files for the ten skills whose Claude
  source frontmatter disables model invocation. Those skills remain explicitly invocable, but are
  no longer selected implicitly by either harness.
- Generated Codex roles preserve full `agents-core:<skill>` ids when translating references from
  Claude plugin-root paths, so role delegation can resolve the intended skill.
- `at` discovers installed plugins and the optional `agents-tasks` seed independently across Claude
  and Codex caches. Mixed installations, semantic version ordering, live-versus-stale cache display,
  and current Codex local/Git marketplace update flows are handled explicitly.
- `at doctor` keeps its repository-only default and adds strict `--claude`, `--codex`, and `--all`
  checks; `at seed-path` exposes the installed seed used to adopt routing updates.

### Changed

- Agent-facing documentation consistently uses full `plugin:skill` ids and documents the distinct
  Claude `/plugin:skill` and Codex `$plugin:skill` invocation forms, Codex hook trust, and `jq`.
- CI and releases run a hermetic Codex compatibility smoke covering plugin installation, all 71
  skills, ten invocation policies, six roles, hooks, updates, task capture, and ledger validation.
  CI tests the minimum supported Codex `0.147.0` and current Codex `0.152.1`; ordinary local checks
  still skip the live smoke when Codex is absent.
- Claude manifests, source hook declarations, slash invocation, and update behavior remain intact;
  the generated Codex additions are derived from the same existing sources.

## 1.2.0 — 2026-08-20

### Added

- `at update` — refresh the marketplace and update every plugin installed from it on this machine,
  with `--check` for a read-only report of what is installed and at which version. Plugins install
  per machine, and `at bootstrap` only ever *installed* them, so an existing machine had no update
  path short of running the harness commands by hand.
- `at doctor` reports routing-table drift: `AGENTS.md` is downstream-owned, so `at init` never
  touches it and skills added upstream stayed unrouted silently. Doctor now names the exact seed rows
  a repo is missing, and points at `/setup-project`.
- `setup-project` gains an adoption mode and `references/adopting-updates.md`: the steps for bringing
  a template update into a repo that already has a contract. Written as desired-state checks rather
  than a per-release changelog, so it works from any starting version and is safe to re-run.

## 1.1.0 — 2026-08-19

### Added

- `grilling` (agents-core): the reusable interview primitive — design tree, frontier, one round of
  numbered questions with recommended answers at a time. `grill-me` moves to agents-core and becomes
  a router over it; `write-a-prd`, `github-triage`, `planning-workflow`, `spec-workflow` and
  `task-spec-workflow` now invoke it instead of restating the technique.
- `domain-modeling` (agents-extras): the glossary/ADR half of `grill-with-docs`, now model-invoked so
  any skill can reach it. `grill-with-docs` becomes a router over `grilling` + `domain-modeling`.
- `wayfinder` (agents-tasks): charts an effort too big for one session as a map — one task file
  holding decision tickets as dotted sub-ids (`T-042.1`) — and resolves them one per session.
- `research` and `wait-what` (agents-core), `to-questionnaire` (agents-extras).
- `writing-for-agents` (agents-extras): how to write anything an agent reads — context pointers, the
  two loads, progressive disclosure, completion criteria, leading words, pruning. `write-a-skill`
  drops the prose advice it duplicated and keeps the marketplace mechanics.
- `codebase-design` (agents-core, + references/deepening.md): one home for the module / interface /
  adapter / depth / seam / leverage / locality vocabulary, the deep-vs-shallow model, the deletion
  test, the dependency categories and the replace-don't-layer testing rule. Six skills used these
  words; three defined "deep module" differently. `tdd/references/deep-modules.md` and
  `interface-design.md` are absorbed into it.

### Fixed

- **`diagnose` referenced a minimised repro that no phase produced.** Phase 2 is now
  "Reproduce + minimise" and produces it. Phase 1 gained a real completion criterion (one command,
  already run, red-capable / deterministic / fast / agent-runnable) in place of "a loop you believe
  in", plus a `## Redact` section and a bundled `scripts/hitl-loop.template.sh`.
- **`github-triage` poisoned its own dedup store.** An enhancement closed as `wontfix` because it is
  *already implemented* is no longer written to `.out-of-scope/`, which is read back as the record of
  prior *rejections*. Triage also gained a redundancy check and an AI disclaimer on posted comments.

### Changed

- `todo-convention.md` documents the optional `## Tickets` section used by wayfinder maps, and the
  two layout rules that keep ticket state from leaking into task state.
- `vertical-slicing.md` gains the wide-refactor exception (expand → migrate → contract), reaching
  `prd-to-plan`, `prd-to-issues` and `prd-to-todos` from one file.
- `ubiquitous-language` now writes into `docs/resources/CONTEXT.md` using `domain-modeling`'s format
  instead of maintaining a competing root `UBIQUITOUS_LANGUAGE.md`; it keeps its distinct
  retrospective/batch trigger. Downstream repos with an existing `UBIQUITOUS_LANGUAGE.md` should fold
  it into the glossary.
- `tdd` confirms the seams tests are written at and names the tautological-test anti-pattern;
  `handoff` redacts secrets and personal data; `improve-codebase-architecture` scopes its search by
  git-log hot spots and screens with the deletion test.
- Skills adapted from `mattpocock/skills` now name that provenance in `metadata.source`.

### Known follow-ups

- `prototype` predates upstream's redesign (logic prototypes as one shareable HTML file; a prototype
  kept on a throwaway branch rather than deleted).
- `github-triage` does not treat external PRs as a request surface.
- No lint enforces the `AGENTS.md` skill rules (name/description/line limits, README skill counts);
  today they hold, but only by hand.

## 1.0.1 — 2026-08-19

Fixes found by actually migrating nine real downstream repositories with `at migrate`,
plus the rollout itself.

### Fixed

- `at migrate --allow-untracked` could delete untracked files that lived *inside* a tree
  it removes (a wholly-untracked ancestor directory, e.g. `?? .claude/`, hid a removal
  target such as `.claude/hooks/` from the leak guard). Containment is now checked in
  both directions.
- `at migrate --commit` used `git add -A` internally in one path, which could sweep
  untracked content into the migration commit; it now stages only the exact paths it
  touched (`git add -u` plus explicit adds), force-added so a downstream's own
  `.gitignore` can't cause a silent partial commit, and rolls back cleanly if the leak
  guard trips.
- `at migrate` on a repo whose untracked path collides with a file the plugin itself
  manages (e.g. a hand-edited untracked `.codex/agents/*.toml`) now **adopts** it
  (backs the old content up to `.no-commit/pre-migration/`, then proceeds) instead of
  silently overwriting it or refusing after the tree was already rewritten.
- `at bootstrap --clean-global-skills` only flagged a global skill symlink as stale if
  its target repo *still had* `_base/`/`playbooks/`. Once a repo is migrated those
  directories are gone, so the symlink is genuinely dangling but was invisible to the
  old check — it now flags any symlink whose target no longer exists, in addition to
  the pre-migration case.
- `scripts/release.sh` rolled its version bump back with `git checkout -- .`, which
  restores the worktree but not the index; a commit failure after `git add -A` could
  leave the bump staged. Rollback now restores both.

### Rollout

Migrated to the plugin layout: `project_r1_redmesh`, `project_r1_edge_node`,
`project_r1_infra`, `bootstrap_work`, `models_playground`, `project_fl_godfather`,
`project_technical_writing` (its downstream-authored `google-docs-refine` skill was
adopted into `agents-personal` first, then dropped from the downstream copy).
`learning_project_vi` was found not to be a consumer of this template (its `template`
remote points elsewhere). `ubuntu-setup` has real in-progress uncommitted work and was
left untouched pending the owner's own commit/stash. Every migration created a
`backup/pre-plugin-migration-<timestamp>` branch before changing anything.

## 1.0.0 — 2026-08-18

The repository stops being a git-merged monolith and becomes a **plugin marketplace plus a
thin seed**. Design: [`docs/specs/2026-08-18-plugin-restructure-design.md`](docs/specs/2026-08-18-plugin-restructure-design.md).
Upgrading an existing downstream: [`docs/migration.md`](docs/migration.md).

### Added

- **Marketplace `agents-template`** with four plugins under `plugins/`: `agents-core`
  (16 skills, 5 hooks, 6 subagent roles, the `at` CLI), `agents-tasks` (22), `agents-extras`
  (17), `agents-personal` (8). Installable natively by Claude Code
  (`.claude-plugin/marketplace.json`) and Codex (`.agents/plugins/marketplace.json`).
- **`at` CLI** (`agents-core`, bash + python3 stdlib): `bootstrap`, `init`, `migrate`,
  `doctor`, `version`, `ledger sync|check|rotate-log`, `reserve`, `repos-check`.
- **Seed** (`plugins/*/seed/`): the ~8 files a downstream owns — `AGENTS.md` (≤ 200-line
  contract with a routing table), `CLAUDE.md`, `.claude/settings.json`, managed `.gitignore`
  and `.gitattributes` blocks, Codex agent mirrors, and optional `docs/tasks_manager/`,
  artifacts, workbooks and repo-registry skeletons. Written once by `at init`, never merged.
- **Codex parity**: generated `.codex-plugin/plugin.json`, `hooks/hooks.codex.json` and
  `codex/agents/*.toml`; the sensitive-write hook now also understands `apply_patch`.
- **Tooling**: `scripts/build.py` (regenerates every derived file, `--check` in CI),
  `scripts/release.sh`, `scripts/install-pre-commit.sh`, `scripts/tests/run-all.sh` (hook,
  ledger, CLI and release tests), `.github/workflows/check.yml`.

### Changed

- Playbooks became **skills** that follow the Agent Skills spec: one `SKILL.md` (≤ 500
  lines) with `references/`, `assets/` and `scripts/` beside it; no wrapper-to-playbook hop;
  harness-neutral descriptions.
- Task ledger slimmed: fewer required fields, optional roadmap horizons, execution logs
  offloadable to `docs/tasks_manager/_logs/` via `at ledger rotate-log`.
- Third-party plugins (superpowers, github) are no longer vendored — install them from
  their own marketplaces.

### Removed

- The vendored template trees and their machinery: `_base/`, `playbooks/`, the three
  generated skill trees (`skills/`, `.claude/skills/`, `.agents/skills/`), the root plugin
  manifest, `.claude/hooks/`, `.claude/agents/`, `.codex/`, `.agents/skill-library.json`,
  `.agents/skills.enabled.json`, `scripts/convert_playbook.py`, and the `.gitattributes`
  merge-driver block. Updates now arrive through the plugin manager, not a `template` remote.
- Dedicated Antigravity/Gemini support (those harnesses read `.agents/skills` anyway).

### Verified

- End-to-end on Claude Code 2.1.234 and Codex CLI 0.147.0: `at bootstrap --local . --claude
  --codex --tasks --extras` installed all three plugins on the first try in both harnesses;
  `at init --all` + `at doctor` passed in a scratch repo; Claude Code's `block-dangerous-git.sh`
  hook blocked `git push --force` and both harnesses' agents saw `AGENTS.md` and the
  `agents-core` skills (`agents-core:tdd`, `$tdd`/`agents-core:execute-plan`). Details and
  token-cost numbers in `docs/meta/RESEARCH_SNAPSHOT.md` "Verification 2026-08-18".

Earlier history: `_base/CHANGELOG.md` before commit `a90cf0d` in git history.
