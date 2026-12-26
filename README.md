# agents-template

A plugin marketplace of operating skills, safety hooks and subagent roles for coding
agents — usable from **Claude Code** and **OpenAI Codex** — plus `at`, a small CLI that
seeds a downstream repository with the handful of files it owns itself.

Nothing here is merged into your project. You install plugins from this marketplace and
run `at init` once; updates arrive through the plugin manager, not through a git remote.

## Install

Claude Code, in a session (or the same two commands as `claude plugin marketplace add …`
and `claude plugin install …` from a shell):

```
/plugin marketplace add toderian/project_template
/plugin install agents-core@agents-template
```

Codex:

```bash
codex plugin marketplace add toderian/project_template
codex plugin add agents-core@agents-template
```

From a clone (both harnesses at once):

```bash
git clone git@github.com:toderian/project_template.git
cd project_template
plugins/agents-core/bin/at bootstrap --local . --claude --codex
```

`at bootstrap` adds both marketplaces, installs the plugins and writes the `~/.local/bin/at`
resolver — after it, plain `at` works everywhere, provided `~/.local/bin` is on your `PATH`
(inside Claude Code the plugin puts `at` on the tool `PATH` by itself). Drop `--local .` to
install from GitHub, add `--tasks` / `--extras` / `--personal` for the other plugins, and
`--clean-global-skills` to list stale global skill symlinks from the pre-1.0 layout.

`at bootstrap` and `at update` also install the [caveman](https://github.com/JuliusBrussee/caveman)
companion from its own marketplace: the `caveman@caveman` plugin in Claude Code (its hooks need
`node`), and the `caveman` skill in Codex through `npx skills add`. The seed settings enable it per
repo, so `at init` and a session restart are all a downstream repo needs. Invoke it as
`/caveman:caveman` in Claude or `$caveman` in Codex. In Claude it is on for every session; in Codex
it is per session, since the skill has no hook there. `at init` also writes a local `.caveman.json`,
ignored by the seed `.gitignore` block, with `defaultMode` left null so it inherits your user-level
caveman config (default `full`): set it to `"off"` to turn terse mode off for that checkout only,
with no risk of committing the change. `CAVEMAN_DEFAULT_MODE=off` in the shell outranks it. The companion
tracks caveman's default branch and is refreshed by `at update`; it is optional, so a missing `npx`
or a failed install is reported but never fails `at bootstrap` or `at update`.

### Shared rules for every repository

`at bootstrap` and `at update` also write a short set of rules to `~/.claude/CLAUDE.md` and
`~/.codex/AGENTS.md`: choose the model before spawning a subagent, limit how many run, and keep heavy
reading out of the main conversation. Every session on the machine loads them, so a repository that needs
no more than that (notes, planning, records) does not need `at init`. Text outside the
`agents-template user rules` markers is yours and is kept; the text between them is replaced on each run.
The source is `plugins/agents-core/seed/user-rules.md`. A headless session started without the `user`
setting source does not load the Claude file.

A subagent spawned without a model runs on the session's model. To make Sonnet the default, `at bootstrap`
and `at update` add this to `~/.claude/settings.json`, and `at init` adds it to a repository's
`.claude/settings.json`, so it also holds on a machine that was not updated yet:

```json
"env": { "CLAUDE_CODE_SUBAGENT_MODEL": "sonnet" }
```

A value that is already there stays; set your own to change it. A model named in the call or in an agent card
still wins. This covers Claude Code only; in Codex the written rules decide. It does not reach
forks or the built-in Explore and Plan agents: in a session on Fable, an `agents-core` hook refuses those unless the call
names a model (a fork only passes with `model: fable`, since it always runs on the session's model).

### Optional add-ons

Tools only some repos need are off until a repo switches them on with `at addon enable <name>`.
Each is an MCP server from its own upstream, pinned to a version and started with `npx`; nothing is
copied into the repo.

| Add-on | What it adds | Upstream |
|---|---|---|
| `browser` | The agent opens the running app in a local headless Chrome: screenshots, console, accessibility checks. Usage statistics are switched off | [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) |
| `shadcn` | Component search and install for React + Tailwind repos that have `components.json` | [shadcn-ui/ui](https://github.com/shadcn-ui/ui) |

`enable` writes the server to `.mcp.json` and enables `agents-extras` (which holds
`agents-extras:frontend-design` and `agents-extras:ui-design-review`) in `.claude/settings.json`.
Commit both, so everyone working in the repo gets the same tools; Claude Code asks each person once
to approve the server. For Codex the server goes into the checkout's git-ignored
`.codex/config.toml`, which Codex loads in a trusted project, so each Codex user runs the same
`at addon enable` once. Codex asks before each tool call of the server; a non-interactive
`codex exec` run cannot answer, so there the tools fail unless the server sets
`default_tools_approval_mode = "approve"`. To set it, replace the managed block in
`.codex/config.toml` with your own `[mcp_servers.<name>]` table; `at` keeps a definition it did not
write. `at addon status` and `at doctor` say what is enabled and what is missing
(Node's `npx`, `components.json`, the Codex step); `at addon disable <name>` removes what `enable`
wrote.

## Use it in a repo

```bash
cd /path/to/your/repo
at init --with-tasks          # write the seed: AGENTS.md, CLAUDE.md, .claude/settings.json, …
at doctor                     # check the repo against the contract
at doctor --all               # check both runtimes when both CLIs are installed
at task brief AUTH-001 --phase 2      # one phase of a task as a self-contained implementer brief
at task brief --check FILE             # a hand-written brief: lists the lines it lacks (scope fence, out of scope, delete, size, check, report)
at task wait-check docs/tasks_manager/_todos/LOC-001-F_save.md --phase 1 --gate "$gate_id" --base "$base_sha" --timeout 220
at task run-state init AUTH-001       # open the resume map for agents-core:execute-plan
at task run AUTH-001 --check "make test"   # drive the whole execute-plan loop from a shell
at task report AUTH-001               # morning report of a run: commits, decisions, parked questions (docs/tasks_manager/_reports/)
at doctor --usage AUTH-001            # inspect routing and usage for one task without writing a report
at context                            # what filled a Claude Code session's context: compactions, growth by source, skills
at task status                        # one line per open run: committed/total, current row, last note, last stop
at task status --all                  # one line per armed run on this machine, with what needs you and held leases
at pr ready --task AUTH-001           # the `ship` list of .agents/checks.json: merge base, bump, check, push, PR; never merges
at pr status --task AUTH-001 --wait 600  # wait for the recorded pull requests to merge
at ruling list                        # your standing answers; add: at ruling add --class C --quote "..." TEXT
at run-guard status                   # what this session must finish before its turn may end (disarm: at run-guard disarm)
at run-guard arm --watch --budget-usd 4 AUTH-001   # plus a watchdog that restarts the session if its process dies
at lease run full-suite --wait 30 -- make test  # one holder per shared resource on this host, others queue (take|release|list|clear|resources; exit 3 = refused)
at check                             # gate before a push of a code checkout: .agents/checks.json commands + flags on added code (unused modules, round-named tests, large fixtures); a pass stamps HEAD
at check --install-hook              # git pre-push hook in this checkout: every push, yours included, needs that stamp (--uninstall-hook removes it)
at worktrees [prune [--yes]]         # list this repo's worktrees; prune --yes removes the clean ones whose branch is merged or whose upstream is gone
at sessions                          # live Claude Code sessions in this repo and its worktrees: status, name, folder, armed run, held leases
at sup status                        # supervisor: packs, workers, questions, leases (setup: agents-tasks:supervise)
at notify "title" < body.txt         # run your notify command (git config agents.notifyCommand "<cmd>", or AGENTS_NOTIFY_CMD); the run guard uses it
at peer enable codex          # opt in, this checkout only: large reviews also ask the other agent CLI
at dispatch enable            # opt in, this checkout: the main session dispatches work to background threads
at addon enable browser       # opt in, this repo: UI skills plus a browser the agent can look through
```

`at task wait-check` observes a historical scripted phase in one local task with a committed
`Maintenance scope` of `translation` or `documentation`. Supply the ID from that phase's
`gate.json` and its full base commit. The result counts checks that passed during the scripted
phase and identifies their reviewed revision (`checked_tree`). It also names the gate blob, phase
commit and final staged tree (`phase_tree`), which includes subsequent bookkeeping changes.
The driver records the staged tree in a commit trailer to bind the exact check list and gate to that
commit. For a matching committed `Maintenance providers` profile, `check_kind` identifies the
built-in catalog or guide format check. Each counted file passed that check in the reviewed Git
tree before bookkeeping. A fresh clone or Git garbage collection can omit an unreferenced reviewed
tree. Missing trees and checks that stopped the phase before commit yield `unknown`.
Verification checks local Git consistency. It supplies neither a signature nor authorization
to advance a run. Older commits support one unambiguous `grep -qx WORD FILE` with a literal
relative path and identical regular file in both trees. Other legacy checks remain unknown. The first observer records the result under the user's
XDG state directory. Linked worktrees of the same repository share the receipt for that task,
phase, base and gate. A positive timeout polls locally every 55 seconds while evidence is missing,
unrelated or unverifiable. The command exits 1 if the deadline expires. The default timeout is zero.

Notifications: when an unattended run stops for you (`BLOCKED`), gives up, ends on an empty last
message (`EMPTY`), or finishes, the run guard runs your own command (`git config agents.notifyCommand
'my-sender --flag'`, read in the session's working directory, or `AGENTS_NOTIFY_CMD`). It is a program with
optional arguments, run without a shell: the title is appended as its last argument and the body comes on
stdin. Put pipes, redirects or `curl` calls in a script and name the script.
The body holds task ids and a one-line reason, no file contents. That text leaves
this machine through whatever command you configured. Nothing is sent when none is set.

Notices are per chat and off by default. A chat sends its run notices only after it opts in: invoke
`agents-core:notify` (or tell the agent "notify me in this chat"), or type `! at notify on`. `at notify off`
switches the chat back and `at notify status` shows its state. `git config agents.notifyChats all` makes every
chat send. Notices sent without a session, such as the supervisor's and a manual `at notify` test, always go.

Moshi, for a phone push that also works from a headless host reached over SSH:

1. Install Moshi and pair this host: `moshi-hook pair --token <pairing-token>`; `moshi-hook status` then says
   `paired`.
2. Run `at update` (or `at bootstrap`). When no notify command is set, it sets
   `git config --global agents.notifyCommand '<path>/moshi-hook notify --source agents-template --strict --title'`.
   Without a paired Moshi it uses `notify-send` when a desktop session exists, and otherwise prints what to set.
3. Test it: `echo body | at notify "test"`.

Unattended runs (`agents-core:unattended-run`, then `agents-core:execute-plan` or `at task run`), in
short; `plugins/agents-core/skills/execute-plan/references/run-state.md` and `scripted-driver.md` have the detail:

- The run guard writes a status file per session (`<session id>.status`: the kind of the last
  let-through stop, `at run-guard status` shows it) and, after a compaction or a resume, reminds the
  session of its open tasks and first open row.
- `at run-guard arm --watch` adds a watchdog that restarts a dead session with `claude --resume`,
  only for a task marked `Watch: on`, within recorded caps (`--max-resumes`, `--budget-usd`; bypass
  mode only with `--allow-bypass`). Those caps and the restarts used live in one record per run;
  `--until` and `--idle` (when to report a silent run) belong to one watcher and are not recorded.
- `at task report <TASK-ID>` writes the morning report to `docs/tasks_manager/_reports/`, with phases,
  commits, decisions, rulings and open questions. Add `--usage` to see requested and observed routing,
  response counts, token totals and p50/p95 input by role. `at doctor --usage <TASK-ID>` prints the
  run's metrics without writing a file. Both commands read local Claude and Codex session records
  linked to scripted dispatch receipts. Coverage counts dispatches with identifiable responses.
  Missing receipts or measurements leave usage unknown. Each usage query scans the linked transcripts again.
- `at task restore <TASK-ID>` explicitly queries a local translation or documentation checkpoint.
  To opt a single-checkout task into this query, set its optional metadata row `Maintenance scope`
  to exactly `translation` or `documentation`. This declaration describes the entire task.
  The command writes up to 8192 bytes of JSON to stdout. Lines refer to the reported task file or
  run-state file. Read the indicated lines for the owner, remaining action, original restrictions,
  criteria and rulings. Spec references support `self` and Markdown under `docs/resources/` or
  `docs/specs/`, including a unique simple heading anchor. They identify cited material.
  `null` means evidence was unavailable. Empty lists describe only the named local record.
  Restore checks the recorded final revision, report hashes and the task's completion entry for a pass.
  It leaves the final gate open. Matching revisions have unknown current validity, and a superseded
  revision is stale. Whole-checkout dirtiness stays unknown. Revision checks cover the most recent
  64 first-parent commits. Missing or unsafe required inputs and oversized records fail closed.
- `at task handoff --task DOC-001 /absolute/checkout` records a host-local observation for an eligible
  maintenance task. Repeat `--task` for up to six named checkout/task pairs. A source-checked read
  compares Git revision and branch, bounded checkpoint bytes, directory membership and evidence pointers.
  It rebuilds the projection for a changed task and returns its observation time. An optional
  `--wake-record DOC-001 copy 3` reads that task's third headless wake result in supervisor profile
  `copy`. It reports that session's historical outcome only when its ID matches a recorded phase worker.
  A copied checkout can carry the same worker ID. Present checkout ownership stays unknown.
  A phase's Agent cell records its assignee. Owner holds and remaining actions link to state lines.
  Accepted gate counts describe checks recorded by the driver. Current lease, checkout-wide dirtiness
  and current authority over the work stay unknown. `--as-recorded` reads existing snapshots by
  their original checkout path, task and optional wake selector. It preserves observation times
  and works offline without checking Git or checkpoint sources or creating storage.
  Observations live under `$XDG_STATE_HOME/agents-template/handoff-observations` (default
  `~/.local/state/agents-template/handoff-observations`). Before publication, the entire selection
  must resolve to Git checkout roots. Storage must lie outside each checkout, its Git common directory
  and the main checkout containing a shared `.git` directory. When a root is unverifiable,
  verified peers can reuse matching observations, but a refresh requires a new invocation with
  verifiable roots. Each unavailable task gets a row and
  makes the command exit nonzero. Existing status, reports and task execution keep their defaults.
- `at task run` honours `After:` lines: a phase that fails is set aside and only its dependants are
  parked; the rest run. `--at-review-cap park|continue` says what happens at the review cap (default
  `park`; `continue` only in an unattended task and never with a critical finding), and exit code 4 means the run finished with parked rows. `--lanes N` (1-3) runs phases whose
  `Files:` fences do not overlap in parallel worktrees, merged wave by wave.
- Live check against the real CLI, by hand (it spends tokens, so it is not in `run-all.sh`, the
  pre-commit hook or CI): `bash scripts/tests/test-unattended-live.sh [E1 ...]`.

`at init` never overwrites a file you own; re-running it is safe. Flags: `--with-tasks`,
`--with-artifacts`, `--with-workbooks`, `--with-repos`, `--all`. Install `jq` before using the
bundled safety hooks. In Codex, open `/hooks` after installation or an update and review/trust the
hook definitions; changed hooks are skipped until their new hash is trusted.

The seed sets Claude's `autoCompactWindow` to 300000. To change one checkout, set a numeric
window in `.claude/settings.local.json`. A top-level `"auto"` there leaves the project value
in place. `at init` adds the key only when absent. On Claude Code 2.1.334 the minimum numeric
window is 100000. A model-specific setting, `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, or a session
override can affect the window. Claude reserves room for summarization before the window fills.

`at doctor --context` shows checkout declarations, relevant environment overrides and the
armed run guard's safe-boundary handoff budget. Add `--usage TASK-ID` to include the task's
receipt-linked compaction observations in time order. The configuration check reads checkout
settings only. User profiles, managed settings, launch flags and the running client's effective
trigger stay unverified. In Codex 0.173.0, `model_auto_compact_token_limit` declares a trigger
limit, `model_auto_compact_token_limit_scope` selects which tokens count, and `model_context_window`
declares model capacity. A positive integer Claude checkout window disables the implicit handoff
budget for both clients, except for an armed Claude coordinator, which keeps its own. Set `git config agents.contextBudget <n>` to select an explicit budget.
The guard accepts up to 19 decimal digits with an optional leading minus. Zero and negative
values turn it off. A malformed or oversized explicit value selects the 150000-token fallback.

It also sets `"env": {"GIT_EDITOR": "true"}`: an agent's shell has no terminal, so a git command
that opens an editor would hang. With it, `git commit` without `-m` aborts at once, `--amend`,
merges and `rebase --continue` keep the default message. `at init` adds the name only when the
repo's `env` has none; set your own value in `.claude/settings.local.json` to change it. This covers
Claude Code only: a Codex session still opens the editor, so pass `-m` there.

## Keep it up to date

Agents close verified tasks through `agents-tasks:complete-task` as part of authorized execution,
then continue an already-authorized task chain. A separate closure request is unnecessary; failed
checks, missing evidence, and explicit human acceptance gates still block completion.

Plugins install per machine, so one update covers every repo that uses them:

```bash
at update --check             # what is installed, and what version
at update                     # refresh the marketplace, the installed plugins and the shared rules
at update --claude            # update only the Claude installation
at update --codex             # update only the Codex installation
```

Restart the CLI afterwards — a running session keeps the old plugins. Then, in each repo,
`at doctor` reports whether the downstream-owned `AGENTS.md` routing table has fallen behind the
plugin seed, and the `agents-core:setup-project` skill adopts the difference (see its
`references/adopting-updates.md`).

Coming from the pre-1.0 template (a repo with vendored `_base` and `playbooks` trees
and a `template` git remote)? Use `at migrate` — it is a dry run by default. Flags:
`--yes`, `--commit`, `--keep-tasks`, `--no-tasks`, `--allow-untracked` (run it with untracked
files in the tree — build output, a huge attachments dir, a WIP file you are not ready to
commit — without stashing or committing them first; `--commit` never sweeps them in). See
[`docs/migration.md`](docs/migration.md).

## Plugins

| Plugin | What's inside | Enable it when |
|---|---|---|
| `agents-core` | 23 skills (plan execution in order or in parallel lanes, unattended runs, dispatch-first mode, structured questions to the user, TDD, diagnose, spec + planning workflows, grilling, colloquium debates, codebase design, handoff, subagent protocol, security review, git discipline, project setup), 10 hooks (5 safety guards, a subagent report-contract check, a run guard that keeps a session from ending a turn mid-run, a reminder of the open run after a compaction or resume, a seed-drift notice at session start, the opt-in dispatch-first mode), 7 subagent roles, the `at` CLI | Always — it is the contract |
| `agents-tasks` | 28 skills: the `docs/tasks_manager/` task ledger and its tooling, task simplification and verification, wayfinder decision maps, knowledge base, design trees (`at design`), exploratory testing against them (`at explore`), workbooks, artifact registry, cross-repo workflows | The repo tracks work as task files, or wants durable notes/registries |
| `agents-extras` | 19 skills: architecture review, domain modeling, GitHub triage and PRDs, UI/frontend review, migration safety, pre-commit setup, skill and agent-doc authoring, repository memory sync | You want the wider review/GitHub/UI toolkit |
| `agents-personal` | 8 skills: writing, editing, Obsidian, teaching, niche migrations | Personal repos; not useful in most codebases |

Skills are invoked by their full id (`/agents-core:tdd` in Claude, `$agents-core:tdd` in Codex) or
picked up by the model from their descriptions. Use `/skills` in Codex to browse and mention an
installed skill. The invocation forms follow the
[official Codex skills documentation](https://developers.openai.com/codex/skills); Codex hook trust
is described in the [official hooks documentation](https://developers.openai.com/codex/hooks).

## Share repository memory between agents

With `agents-extras` installed, run `/agents-extras:sync` in Claude Code or `$agents-extras:sync` in
Codex. Add `preview` for a read-only merge proposal. Either invocation reads both agents' saved
memories for the current repository, reconciles them into `.no-commit/agent-memory/MEMORY.md`, and
adds project instruction pointers so both agents read that shared context. Conflicts are surfaced
for resolution; native stores stay intact. Global preferences and other repositories are excluded.

This is an explicit, machine-local sync. Rerun it after new learnings; an already-running peer must
read the shared index or restart. Codex's generated native memory files are not overwritten. The
skill reports missing sources and unresolved conflicts rather than claiming complete synchronization.

## Layout

```
.claude-plugin/marketplace.json   generated — Claude view of the four plugins
.agents/plugins/marketplace.json  generated — Codex view of the same four
plugins/<name>/                   the plugins themselves
  .claude-plugin/plugin.json      source of truth for name/version/description
  .codex-plugin/plugin.json       generated
  skills/, agents/, hooks/, seed/, bin/, lib/
scripts/build.py                  regenerates every derived file (--check verifies)
scripts/release.sh                version bump + build + tests + tag
scripts/install-pre-commit.sh     installs the pre-commit gate
scripts/check-addon-pins.sh       compares the add-on pins with npm
scripts/tests/run-all.sh          the whole test suite
docs/specs/, docs/meta/, docs/migration.md
```

## Developing

```bash
python3 scripts/build.py          # regenerate derived files (marketplaces, codex twins)
python3 scripts/build.py --check  # fail if anything is out of date
bash scripts/tests/run-all.sh     # build check + plugin validation + hook/ledger/CLI tests
scripts/install-pre-commit.sh     # once: gate every commit on that suite
```

Sources of truth and the rules for changing them are in [`AGENTS.md`](AGENTS.md).
The pre-commit hook runs `run-all.sh`; CI runs every part of it that does not need the CLI.

Release:

```bash
scripts/release.sh 1.1.0 --dry-run   # show the plan
scripts/release.sh 1.1.0             # bump all four plugins, build, test, commit, tag
git push && git push --tags
```

`claude plugin tag plugins/agents-core` can additionally publish a per-plugin tag.

## More

- Design: [`docs/specs/2026-08-18-plugin-restructure-design.md`](docs/specs/2026-08-18-plugin-restructure-design.md)
- Migration from the pre-1.0 template: [`docs/migration.md`](docs/migration.md)
- Changes: [`CHANGELOG.md`](CHANGELOG.md)
- Refresh process for this repo's doctrine: [`docs/meta/UPDATE_PLAN.md`](docs/meta/UPDATE_PLAN.md), [`docs/meta/RESEARCH_SNAPSHOT.md`](docs/meta/RESEARCH_SNAPSHOT.md)

Licensed under Apache-2.0 ([`LICENSE`](LICENSE)).
