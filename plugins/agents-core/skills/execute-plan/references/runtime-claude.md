# Runtime: Claude Code

Use this reference when you can dispatch the plugin's named subagents (`implementer`, `reviewer`,
`security-auditor`, `spec-validator`, `plan-critic`) and resume a finished one by its id.

## Dispatch

- Start a subagent with the named card as its type and the prompt from `references/briefs.md`. The
  card's `tools` list already fences it: implementers cannot spawn subagents, reviewers cannot edit.
- Run every agent whose reply is a report (implementer, reviewers) in the **background**, so its
  output file can always be saved with the `jq` line in §"Failure handling". Wait for the
  implementer's completion notice (`Run: WAITING implementer`) — you need its status before packaging the diff.
- Run the phase reviewers **in parallel in one turn** (sized to the phase per SKILL.md step 5.6:
  one `Stage: both` reviewer for a small phase; otherwise two, plus security when applicable),
  each read-only; each reply is the report, which the stop hook saves to its `Report:` path. Do the same
  for the final review (the unanchored reviewer and the peer). They must not see each other's
  replies; you merge the verdicts. In small mode you are the implementer.
- Pass paths, not contents. The subagent reads `brief.md` and `diff.patch` itself.
- Every subagent still receives the repo's CLAUDE.md/AGENTS.md hierarchy by default. That is fine for
  implementers (repo conventions) but is pure overhead for reviewers of a diff; when the downstream
  contract is long, a project may set `omitClaudeMd: true` on its own reviewer card override.

## Resume for fix rounds 1–2

A finished subagent returns an id. Record it in the `Agent` column of the row, and for fix rounds
1–2 send the round prompt **to that id** instead of starting a new implementer: it keeps its working
memory of the phase and the warm prompt cache. Round 3 is always a fresh implementer on the strongest
model.

Ids are valid inside the session that created them (and a `claude --resume` of it). On a resumed run
in a new session, ignore the stored id and dispatch fresh; `state.md` is the source of truth.

## Model hints

Set the model and the effort on the spawn itself; both outrank the card. Every card defaults to Opus,
whatever model your own session runs. Never pass `inherit` and never pick "the strongest available": the
orchestrating session may run a top-tier model (Fable) that is reserved for it.

| Dispatch | Model | Effort |
|---|---|---|
| implementer, rounds 1–2 | Opus (the card default) — the brief carries the decisions; Sonnet for a mechanical phase | medium |
| implementer, round 3 and final fix wave | Opus | high |
| phase reviewers, scoped re-review | Opus | high |
| plan-critic, final reviewers, security-auditor | Opus | highest available |
| a hard planning or architecture decision the plan left open | Fable, set explicitly on that one dispatch | highest available |

## Isolation

Phase implementers may run in an isolated worktree when the phase touches files you also need to keep
editable in the main tree; the card can request it. When they do, package `diff.patch` from that
worktree, and apply the patch to the main tree before review and commit. The default — the shared
tree with a strict scope fence — is simpler and is what the loop assumes. Prefer the worktree for a
repository whose content you do not trust: an implementer with Bash approval executes what it reads,
and a worktree keeps that blast radius away from your main tree until you have seen the diff.

## Failure handling

- A subagent cut off mid-run returns partial output flagged as such: treat it as `BLOCKED`,
  keep its `report.md` if written, and re-dispatch fresh with a note about what was already done.
- A reply without a `## Status:` block is not a report. The plugin's `SubagentStop` hook
  (`require-subagent-status.sh`) already sends a role subagent back once for it; if the reply still
  lacks the block, re-dispatch fresh rather than nudging by id again.
- The same hook saves the reply to the prompt's `Report:` path. When that file is missing, save a
  background agent's reply from its output file after the completion notice (a running agent's file holds
  an interim text): the last assistant text, byte for byte, never retyped:
  `jq -js '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text] | last // empty' <output_file> > <path>`
  A foreground reply that was not saved has no output file: resume the agent by its id with "reply
  again with the `Report:` line", never retype it.
- Hooks shipped with the plugin block dangerous git and secret-path writes inside subagents too; a
  blocked subagent reports `BLOCKED` and you decide, you do not route around the hook.

## Peer check

`at peer run` needs no `--from` here: Claude Code marks its shell commands and is detected. Start it
with the Bash tool's `run_in_background`, next to the native reviewers, with cwd = the checkout that
holds the code diff, and wait for its notice. A shell `&` or `nohup` sends no notice (the hook blocks it).

## Scripted alternative

`at task run <TASK-ID>` drives the same loop from a shell with one `claude -p` process per dispatch
(`--append-system-prompt` carries the role card; implementers run `--permission-mode acceptEdits
--allowedTools Bash` so they can run tests, with the plugin's dangerous-git/bash hooks still gating
each command; reviewers run `--permission-mode dontAsk --disallowedTools Edit Write …`;
`--resume <session>` for fix rounds 1–2; `--max-budget-usd` and a timeout on every process). Use it
when no session should hold the run at all; it stops at the fix-loop cap instead of adjudicating.
See `references/run-state.md` §"Scripted driver".
