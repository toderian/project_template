# Context budget (step 5)

A coordinator armed with `at run-guard arm --coordinator` on Claude Code has a budget of about 110k even when
`autoCompactWindow` is set (a compaction restarts at 70k to 88k, a fresh session at about 55k). Other armed runs, in a repo that sets
`autoCompactWindow`, have no budget stop unless `git config agents.contextBudget` is set explicitly; after a compaction,
re-read `state.md` before the next row. Past ~150k tokens of context (110k for the coordinator; `git config agents.contextBudget` sets both), do not start
another phase. Finish the current one (commit, close the row), add `Note: handoff: <next row; open
findings files; anything a fresh session needs that is not in the file yet>` to `state.md`, commit it,
and end the turn on the line `Run: HANDOFF`. A fresh session resumes from the file
([run-state.md](run-state.md) §"Resume"). End on `Run: HANDOFF` only when someone can start that fresh session:
the owner is present, the run is watched (`Watch: on`) or a supervisor runs it. In a run nobody watches, write the
handoff note at the phase boundary and continue, because a stop there waits for the owner. In an armed run the
context guard measures before every `at task phase start`, `at task brief`, hand-written `brief.md` and
implementer dispatch that opens a phase, with no commit needed, and adds a note while context is past the budget;
after a commit past the budget it also says so. With `git config agents.contextGuard strict` it refuses those
steps instead (reviews, fixes, handoff writes and stops are never refused).
Without a supervisor the owner is notified to clear the session and start
`agents-core:execute-plan <TASK-ID>` again; under a supervisor (`AGENTS_SUPERVISOR` set) the supervisor starts the fresh session.
Where the guard is not armed (`at run-guard arm` exited 3), keep the budget by hand: finish the
phase, write the `Note: handoff:` line, commit, say "start a fresh session and run agents-core:execute-plan
<ids>", and end the turn on `Run: HANDOFF`. A limit is never a `Run: BLOCKED`.

## Waiting and status reads

Every wake re-reads the whole context, so a wait costs tokens per wake, not per minute.

- Wait for a subagent in one blocking wait, with the longest timeout the harness allows (up to one hour).
  Wait for a background job with `at job wait` (below). When either expires and the work still runs, wait again.
- A job the agent starts: `at job run --name N -- <cmd>`, then `at job wait N` (or `at job run --wait`). A
  log or run-folder file it does not own: `at wait --file F --match RE [--fail RE]`. Call either with the
  Bash parameter `timeout: 600000`: the wait stops itself with exit 124 and
  `still running; wait again: at job wait N`; run that line again. It stops at 170 s in a Claude Code session, whose
  Bash tool moves a longer call to the background, else at 540 s; `AGENTS_JOB_WAIT_TIMEOUT` sets it. `at job wait N`
  finds a job started from another checkout when only one has that name. Never write a `sleep` or `until` loop in a
  Bash call (a job may, below), and never wait on `docker ps | grep <image>`: it matches other sessions' containers.
- Never poll a running job with short waits, and never re-read its log on a timer. Read the log once,
  after the job ended or its wait expired.
- Read state through the command that already summarises it, not by parsing files or calling `git
  worktree` and `gh` by hand: `at task report --usage <TASK-ID>...` (verdicts, follow-ups, usage),
  `at task status` (checkpoints), `at sup status --json` (a supervised pack), `at sup worktree <TASK-ID>`
  and `at sup land <TASK-ID>` (a supervised task's worktree and landing), `at pr status|merge|stack`
  (pull requests).
- A resource another session may use (a lab container or host, a device, a port, a checkout several
  worktrees link to, a suite the host can run only once at a time) is taken with `at lease run <resource>
  --for <TASK-ID> --ttl <estimate × 1.5, minutes> --wait <minutes> -- <command>`; several commands in a row
  hold it with `at lease take <resource> --for <TASK-ID> --ttl <minutes> --wait <minutes>` and end with
  `at lease release <resource>`. `--wait` queues first come first served, so run it as a job (`at job run
  --name <resource>-lease -- at lease run …`, then `at job wait <resource>-lease`, again on exit 124) and do
  other work meanwhile. Exit 3 means held and not waited for, or the wait ran out: report the holder line it
  prints. `at lease list` shows every holder, its task, the time left and who waits. Never find out who
  uses a resource with `pgrep` or `docker ps`, and never arrange it by messaging the holder.
- A repo declares its shared resources in `.agents/resources.json` (the host's in
  `~/.config/agents-template/resources.json`): `{"<name>": {"what": "<one line>", "match": ["<regex of a
  command that uses it>"], "idle_minutes": 15}}`. `at lease resources` lists them with holder and queue. A
  command that matches gives its session an automatic lease, renewed by each later matching command and freed
  after `idle_minutes` without one; a second session is refused with the holder and the line to queue with.
  A job that uses the resource without sending commands (a long scan) holds it with `at lease run`.
  The plugin ships a default `suite` resource: a full test suite (bare `pytest`, `npm test`, `go test ./...`,
  `cargo test`, `make test`, `mvn test`, `gradle test`, `at check` with no arguments) or a heavy build (`npm run
  build`, `docker build`, `cargo build`, `mvn package`) runs one at a time per host. It is never leased
  automatically: the hook refuses the bare command and prints the one to run instead, `at lease run suite
  --wait 60 -- <the command>`. That lease lasts exactly as long as the command, is released when it exits and
  queues first come first served; run it as a job to keep working (`at job run --name suite-lease -- at lease
  run suite --wait 60 -- <command>`, then `at job wait suite-lease`). A scoped run (a path, `-k`, `::node`,
  `--filter`) is not leased; a bare `pytest tests` is the whole suite. Cap workers (`pytest -n 4`,
  `--maxWorkers=50%`): `-n auto` and `--maxWorkers=100%` are refused, also inside the wrapped command. A repo
  script that runs the whole suite (`bash scripts/tests/run-all.sh`) is declared per repo, not built in:
  `{"repo-suite": {"match": ["^bash scripts/tests/run-all\\.sh"], "wrap": true}}` adds it next to the default
  and refuses it unwrapped the same way (`at lease run repo-suite --wait 60 -- <command>`). Declare `suite` yourself to replace the default, or `{"suite": null}` to
  turn it off. An entry with `"wrap": true` is refused unwrapped like the default; an entry without it keeps
  the automatic lease above.
  An `at lease take` lease of a declared resource that is past its TTL and saw no matching command for
  `idle_minutes` passes to the next taker, so a stalled session never keeps a resource; the entry's optional
  `"restore": "<command>"` runs first (in the repo root) and, when it fails, the resource is owed and the
  owner restores it. Declare `restore` for a resource a half-finished run leaves unusable. Add the
  entry in the commit that creates a resource other sessions can reach; patterns cover the commands that
  change or load it, not the ones that only read (`docker logs`).
- An entry with `"kind": "service"` or `"host"` (a preview, a lab) needs no `match` and may carry `port`,
  `serve`, `stop`, `health`, `url`, `restore` and `max_hours` (the TTL, default 24). Hold it with
  `at lease take <name> --for <TASK-ID>`; `serve` starts only with `--serve`, and `at lease release <name>` ends
  what that started and runs `restore`. `at lease resources --health` runs the health checks; the plain listing
  runs nothing. The next `take` takes such a hold over when its task is archived (with no task file: its run
  state is committed with every row done), else by the overdue rule above. The coordinator runs neither `--serve` nor `--health`.
- A check that repeats (CI status, a fleet command) is one job that loops it and speaks only on a change or
  failure (exit 1: the check failed; exit 0: its output changed), so the main thread takes no turn between changes. Pass the check as arguments so its quotes survive:
  `at job run --name C -- sh -c 'f=1; while :; do o=$("$@" 2>&1) || { echo "$o"; exit 1; }; [ -z "$f" ] && [ "$o" != "$p" ] && { echo "$o"; exit 0; }; f=; p=$o; sleep S; done' check <cmd…>`.
  Then one background Bash `at job wait C --timeout <seconds>`; its notice wakes the thread. Read the output
  once, act, start the job again. The check prints only stable fields: no timestamps or elapsed time.
- `context-guard.sh codex` sets `AGENTS_CODEX`, which keeps Codex on the pre-coordinator budget rule.
