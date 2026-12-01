# Runtime: Codex

Use this reference when you can spawn agents from the project's `.codex/agents/*.toml` roles
(`implementer`, `reviewer`, `security-auditor`, `spec-validator`, `plan-critic` — generated from the
plugin's agent cards, so the contracts match Claude Code's) but cannot resume a finished agent by id.

## Dispatch

- Spawn a subagent with the role name and the prompt from `references/briefs.md`. The role's
  `developer_instructions` carry the card; your prompt carries the paths and the contract. The parent
  receives the agent's final summary — insist on the status block by naming the reply limit.
- Roles do not carry tool fences on Codex. Restate them in the prompt every time: implementers "do
  not commit, do not spawn agents"; reviewers "read-only, do not edit files".
- Run the phase reviewers in parallel; they are read-only, so parallel is safe. Never run two
  write-capable agents on the same tree at once: one implementer at a time.
- Subagents inherit the parent's sandbox. Run the session with a workspace-write sandbox; in a
  non-interactive run any action that needs a new approval fails inside the subagent and surfaces to
  you as an error, which you treat as `BLOCKED`.
- Pass paths, not contents.

## Fix rounds: fresh every time

There is no resume-by-id. Every fix round is a fresh dispatch of the same role with the round prompt
and the `findings-R.md` path; the `Agent` column stays `—`. Because the new agent has no memory of
the phase, the round prompt must also name the implementer's `report.md` and earlier `report-fix-R.md`
files so it can read what was already done. Round 3 still switches to the strongest model.

## Model hints

The spawn takes a model override and a reasoning-effort override; omitted, the child inherits the
parent's. This section is the repository's standing instruction to set them, which is the explicit
request the spawn tool asks for before an override:

| Dispatch | Model | Effort |
|---|---|---|
| implementer, rounds 1–2 | the default subagent model | medium |
| implementer, round 3 and final fix wave | strongest available | high |
| phase reviewers, scoped re-review | strongest available | high |
| plan-critic, final reviewers, security-auditor | strongest available | highest available |

A model and effort the runtime does not support together are refused with the supported efforts
listed: retry once with the nearest one. Where a session cannot override per spawn, run the whole
session on the model and effort you would want the reviewers to have.

## Hooks

The plugin's hooks are installed through `hooks.codex.json`; after `at update`, review and trust
them in `/hooks` or they silently stay off. They apply to subagents as to the parent; the
`SubagentStop` hook sends a role subagent back once when its final message lacks the `## Status:`
block, so a missing block after that means re-dispatch fresh.
Once the hooks are trusted, the run guard and context budget work in Codex. Arm without `--watch`,
which is not supported in Codex. Past the context budget, finish the phase and end the run on
`Run: HANDOFF` as in Claude.
The budget rule is the same as in Claude and reads the repo's `.claude/settings*.json`.
In a seeded checkout, `autoCompactWindow` is set, so there is no budget stop; Codex compacts on its own
at `model_auto_compact_token_limit` in `~/.codex/config.toml` (not written by `at init`).
Set `git config agents.contextBudget <n>` for the `Run: HANDOFF` stop.

## Peer check

Pass `--from codex` to `at peer run` and `at peer status`. The peer (`claude -p`) needs the network:
run the command outside the sandbox when asked for approval, or enable `network_access` under
`[sandbox_workspace_write]`; otherwise it exits 3: the gate goes on without the peer, or is BLOCKED when
the code checkout is `required`. Run it in the foreground, never detached with `&` or `nohup`, with
cwd = the checkout that holds the code diff.

## Two more fallbacks

- **Scripted driver**: `at task run <TASK-ID> --harness codex` runs the same loop with no
  orchestrator session at all — one `codex exec` process per implementer or reviewer dispatch
  (`--yolo`: no sandbox and no approvals, so reviewers stay read-only by prompt alone;
  `--dangerously-bypass-hook-trust`: every enabled hook runs after a plugin update without the interactive `/hooks` review; `gpt-6-sol` unless `--model` is set, under
  `--cyber-access-program daybreak_blue`; the role card prepended to the prompt, `-o` for the final message), the identical `_runs/` files, and a commit per phase. It does not adjudicate: at the
  fix-loop cap it marks the row `blocked` and exits 1 for you to add `Ruling:` lines and rerun. See
  `references/run-state.md` §"Scripted driver". It refuses a run whose `state.md` `code_repo`
  is another checkout (exit 2); use this skill there. Never start `claude -p` or `codex exec` by hand for a
  role: `at peer run` and `at task run` carry the model, flags, scope fence and caps.
- **Inline**: no subagent tooling in this session — switch `runtime:` to `inline` and follow
  `references/inline-execution.md`.
