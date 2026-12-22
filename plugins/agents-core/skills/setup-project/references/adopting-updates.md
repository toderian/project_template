# Adopting a template update

What to bring into a repo that already uses the template, after the plugins are updated
(`at update`) and the CLI restarted.

Written as **desired state**, not as a per-release changelog: every item below is a condition to
check and fix, so it is safe to run from any starting version and safe to re-run. Nothing here needs
to know which version the repo adopted last.

A session that starts in a repo behind the seed says so in one line (the `agents-core`
session-start hook runs `at doctor --drift`); `at doctor` has the detail.

Work through it in order. Anything ambiguous is a **stop**: ask the user rather than guessing, because
these files are downstream-owned.

## 1. The seed files are current

```bash
at init          # add the flags for what this repo already has, see below
```

`at init` never overwrites a file the repo owns; it reports `created` / `kept` / `merged` per file.
Infer the flags from what is already there, so nothing gets dropped:

| Present in the repo | Flag to pass |
|---|---|
| `docs/tasks_manager/` | `--with-tasks` |
| `artifacts/README.md` | `--with-artifacts` |
| `workbooks/README.md` | `--with-workbooks` |
| `.config/repos.project.md` | `--with-repos` |

Done when `at init` reports no `created` rows you did not expect. `.codex/agents/*.toml` are
copied, never merged: when a plugin release changes an agent card (the 1.4.x releases changed the
implementer and reviewer contracts), refresh them from the installed plugin —
`cp "$(dirname "$(at seed-path)")/../codex/agents/"*.toml .codex/agents/` — and commit the result. A `merged` row for
`.claude/settings.json` usually means a plugin the seed newly enables (such as the
`caveman@caveman` companion) was added; Claude Code installs it at the next session start, and
`at doctor` lists each plugin the seed enables so a repo that is still missing one shows a `WARN`.
The same merge unions the seed's `permissions.deny` and `permissions.ask` rules into the repo's
lists and keeps every rule the repo added; `at doctor` names any seed rule still missing. It also
drops the retired rules: the no-op `Write(./.creds/**)` and, since 1.8.1, `Read(./.creds/**)`.
A `created` row for `.caveman.json` is expected once: it is the local, git-ignored caveman switch,
seeded with `defaultMode: null` (inherits the user-level caveman config, `full` by default). Set it
to `"off"` or `"lite"` for work where output wording is the product, such as dataset generation;
`CAVEMAN_DEFAULT_MODE=off` in the environment outranks it, and a committed `.caveman/config.json`
sets a repo-wide default for everyone. Leave `.caveman.json` itself out of any commit.

## 2. The routing table covers what the seed routes

`AGENTS.md` is downstream-owned, so `at init` leaves it alone — new skills stay unrouted until
someone merges them in. This is the step that actually needs an agent.

`at doctor` names the gap: *"AGENTS.md routing table is N row(s) behind the plugin seed: …"*.
Resolve the active agents-core seed with `at seed-path`; this follows whichever harness supplies
the running `at` instead of assuming a Claude-only environment variable.

Merge the missing rows into the repo's table:

- **Keep every local row.** A downstream row that has no seed equivalent is deliberate; never drop it.
- **Preserve local edits to a shared row.** If a row's key matches but the wording differs, the repo
  may have customised it — keep the local wording and add only what the seed's row newly mentions.
- **Insert each new row next to its seed neighbours**, so the table keeps the seed's reading order.
- **Stop and ask** when a seed row conflicts with a local row rather than extending it.

Done when `at doctor` reports *"AGENTS.md routing table matches the plugin seed"*.

For direct task execution, also compare the seed's **Operating loop** with the repo's instructions.
Doctor compares routing row keys. An existing row can pass while nearby prose still tells the
parent to implement small tasks or end its turn between phases. Reconcile those directions with
the owner's routing policy and preserve the repo's other instructions.

Watch the size: `at doctor` warns past 200 lines, and adding rows can cross it. If it does, say so —
trimming a downstream's own content is the user's call, not yours.

## 2a. "Autonomy and git" matches the seed

After `at init`, `at doctor` warns for each seed bullet of "Autonomy and git" that the repo's `AGENTS.md` lacks
(with its exact text), and for lines that contradict the seed (`AGENTS.md:<line>`).

- **Missing bullets:** insert them without asking; they are additive. Keep the repo's own lines. A bullet that
  would sit beside a stricter local line (the L3 one beside "no pushes") goes into the question below instead.
- **Contradicting lines:** raise them to the owner once, all in one question, recommending deletion. Change
  them only on the answer. Doctor matches the previous seed's autonomy and push lines and plain push bans
  ("No pushes", "Never push", "Push only when the owner asks", "All pushes require owner approval"). Other
  wording passes, so also read the section yourself and put what you find in the same question.

## 2b. Removed skill ids

Releases occasionally delete a skill whose job another one now covers. `at doctor` warns
*"AGENTS.md routes to a removed skill: …"* while a downstream table still names one; replace the id
with its successor and keep the row's wording otherwise:

| Removed in | Old id | Use instead |
|---|---|---|
| 1.5.0 | `agents-core:grill-me` | `agents-core:grilling` |
| 1.5.0 | `agents-extras:grill-with-docs` | `agents-core:grilling` + `agents-extras:domain-modeling` |
| 1.5.0 | `agents-core:research` | a `researcher` dispatch (`agents-core:subagent-protocol` §"Research dispatch") |
| 1.5.0 | `agents-core:task-spec-workflow` | `agents-tasks:add-task` step 4b (references/spec-sections.md) |
| 1.5.0 | `agents-tasks:prd-to-plan` | `agents-core:planning-workflow` step 7 "From a PRD" |

Also grep the repo's own skills, docs and `.prompts/` for the old ids; the plugin's generated
`.codex/agents/*.toml` never referenced them.

## 3. Conventions the current plugins expect

Check each; fix only what is actually present.

- **One glossary.** The project glossary is `docs/resources/CONTEXT.md` (or the contexts named by
  `docs/resources/CONTEXT-MAP.md`); a root `CONTEXT.md` is a pointer or legacy fallback. If a root
  `UBIQUITOUS_LANGUAGE.md` exists, fold its terms into the glossary and delete it — it competes with
  the file every other skill reads.
- **No legacy tree.** `_base/`, `playbooks/`, `.claude/skills/`, `.claude/hooks/`, `.claude/agents/`
  or `.agents/skills/` means the repo predates the plugin layout: stop and run `at migrate` instead
  of continuing here.
- **Status line.** `.claude/statusline.sh` exists and `.claude/settings.json` points at it, unless
  the repo set a `statusLine` of its own — `at init` never replaces a custom one.
- **Run state.** `docs/tasks_manager/_runs/` exists (seeded by `at init --with-tasks`) and the
  managed `.gitignore` block carries the `_runs/**/diff.patch` and `_runs/*/lock` rules — re-run
  `at init` if the block predates them. Codex users open `/hooks` once after the update to trust the
  `SubagentStop` hook (`require-subagent-status.sh`); untrusted hooks stay silently off.
- **Peer check (optional, ask first).** With both Claude Code and Codex installed, `at peer enable
  codex` or `at peer enable claude` lets large-work reviews also ask the other CLI. It sends repo
  content to that CLI's provider, so it is the user's decision per checkout, never a default. It is
  local git config: nothing to commit.
- **UI add-ons (optional, ask first).** Only in a repo that builds UI: `at addon enable browser`
  lets the agent see the rendered page, and `at addon enable shadcn` adds component search in a
  React + Tailwind repo with `components.json`. Both need Node's `npx`. Commit the `.mcp.json` and
  `.claude/settings.json` changes; `at doctor` then tells each Codex user to run the same command
  once for their checkout.
- **Seed wording (1.8.0).** `AGENTS.md` is the repo's own file, so new seed lines never arrive by
  themselves. Compare its "Operating loop" and "Principles" with the plugin seed and offer the three
  additions: Frame states assumptions and presents competing readings; the surgical-diff principle
  matches existing style and reports unrelated problems instead of fixing them; "Simplicity first"
  bars unrequested features, options, abstractions and error handling.

## 4. The ledger is consistent

With `docs/tasks_manager/`:

```bash
at ledger check
at repos-check          # when the repo has .config/repos.project.md
```

`at doctor` runs the ledger check for you. Duplicate task IDs are the common finding after a gap
between machines: two task files can claim one ID when one of them was never committed. **Never
renumber or delete a task to clear the error** — report the collision, name both files and their
`Created` dates, and let the user choose which survives.

## 5. Commit

Stage only the files this adoption touched — typically `AGENTS.md`, `.claude/settings.json`,
`.claude/statusline.sh` — and never `git add -A`: downstream repos routinely carry unrelated
untracked work.

```
chore: adopt agents-template <version>
```

with the `What changed:` / `Why:` / `Checks:` body the repo's own `AGENTS.md` asks for.

## 6. Report

Say what changed, what `at doctor` says now, and every decision left to the user: a collision you
did not resolve, a size warning you crossed, a legacy tree needing `at migrate`.
