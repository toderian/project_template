# Runtime: Claude Code

Use this reference when you can dispatch the plugin's named subagents (`execution-worker`, `implementer`, `reviewer`,
`security-auditor`, `spec-validator`, `plan-critic`, `browser-checker`) and resume a finished one by its id.

## Dispatch

- Start a subagent with the named card as its type and the prompt file `at task phase` wrote (`references/briefs.md`). Select the identifier exposed by the launcher (for example, `subagent_type: agents-core:reviewer`). Start an independent reviewer with the criteria, snapshot and evidence paths. Check the actual loaded card. Readers have no shell or file edit tools. The execution worker packages the diff, reports and any requested check output. A reviewer returns its report.
- Launch report-producing workers in the **background** and collect their terminal results.
  When authorized work is runnable, dispatch it in this turn. To wait out of turn in a
  coordinator run, use `Run: WAITING <live task or timer ID> <optional description>` for a
  verified wake. Put the exact ID first. Otherwise wait in-turn for the worker's result.
- Run the phase reviewers **in parallel in one turn** (sized to the phase per SKILL.md step 5.6:
  one `Stage: both` reviewer for a small phase; otherwise two, plus security when applicable),
  each read-only; each reply is the report (contract: `agents-core:subagent-protocol`). Do the same
  for the final round (the checks, the validator, the unanchored reviewer, the peer and the focus seats, all in
  the one message of SKILL.md step 6). They must not see each other's
  replies; you merge the verdicts. Small mode uses one scoped implementer.
- Pass paths, not contents. The subagent reads `brief.md` and `diff.patch` itself.
- Every subagent still receives the repo's CLAUDE.md/AGENTS.md hierarchy by default. That is fine for
  implementers (repo conventions) but is pure overhead for reviewers of a diff; when the downstream
  contract is long, a project may set `omitClaudeMd: true` on its own reviewer card override.

## Resume for fix rounds 1–2

A finished subagent returns an id. Record it in the `Agent` column of the row, and for fix rounds
1–2 send the round prompt **to that id** instead of starting a new implementer: it keeps its working
memory of the phase and the warm prompt cache. When the gate allows a third repair, use a fresh implementer at the selected strong setting.

Ids are valid inside the session that created them (and a `claude --resume` of it). On a resumed run
in a new session, ignore the stored id and dispatch fresh; `state.md` is the source of truth. In a new session start a fresh execution worker; within a session reuse the idle one (`agents-core:dispatch-first`).

## Model hints

Set the model and the effort on the spawn itself; both outrank the card. Take both from the model policy:
`at models show` lists every role, `at models resolve <role> [--variant V]` prints one (the plugin's
`model-policy.json`, overridden by the repo's `.agents/model-policy.json`). The shipped Claude cards carry the
policy's `model:` and `effort:` for their role, whatever model your own session runs. Never pass `inherit` and
never pick "the strongest available": the orchestrating session may run a top-tier model that is reserved for it.
The `frontier` tier (`--tier frontier`) runs only on the owner's request, as in `agents-core:subagent-protocol`.

When a role in this table resolves to `opus` and runs on the `implementer` or `reviewer` card, put `Opus reason: <why>`
in the prompt, for example `Opus reason: final review`; a hook refuses the call without it.

| Dispatch | Role to resolve |
|---|---|
| implementer, rounds 1–2 | `implementer` (`--variant budget` for a mechanical phase, `--variant risky` when an error could lose data) |
| implementer, round 3 and final fix wave | `escalation` |
| phase reviewers, scoped re-review | `reviewer` |
| final reviewers | `final-reviewer` |
| plan-critic, security-auditor | `plan-critic`, `security-auditor` |

## Isolation

Use one writer per checkout. Dispatch independent writers in disjoint worktrees. A worktree
separates changes but shares the host's read access. For blind validation use a fresh agent on a
test host exposing only the public interface and a writable test directory. Verify the checkout,
Git metadata and implementation reports cannot be opened there. The shared-host Claude scripted
adapter reports a capability blocker for blind validation. The execution worker can select an
authorized isolated adapter, including the Codex public executable adapter described in its reference.

## Failure handling

- A subagent cut off mid-run returns partial output flagged as such: treat it as `BLOCKED`,
  keep its `report.md` if written, and resume it by id with a note about what was already done; fresh only if the resume fails.
- A reply without a `## Status:` block is not a report. The plugin's `SubagentStop` hook
  (`require-subagent-status.sh`) already sends a role subagent back once for it; if the reply still
  lacks the block, re-dispatch fresh rather than nudging by id again (the hook already nudged that thread once; a thread that returned past its budget also starts fresh).
- When the hook did not save the reply and the `Report:` file is missing, have the execution worker save a
  background agent's reply from its output file after the completion notice (a running agent's file holds
  an interim text): the last assistant text, byte for byte, never retyped:
  `jq -js '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text] | last // empty' <output_file> > <path>`
  A foreground reply that was not saved has no output file: resume the agent by its id with "reply
  again with the `Report:` line", never retype it.
- Hooks shipped with the plugin block dangerous git and secret-path writes inside subagents too; a
  blocked subagent reports `BLOCKED` and you decide, you do not route around the hook.

## Peer check

For an execute-task run, the execution worker launches `at peer run --from claude` from the code
checkout. Use a tracked background job and return its completion notice to the parent.

## Scripted driver

The execution worker can run `at task run <TASK-ID> --harness claude`. Writable roles receive checkout-scoped file tools. Bash is enabled only when the installed CLI reports an active strict sandbox. Otherwise the implementation worker returns executable checks for the execution worker. Readers receive only Read, Glob and Grep
with strict MCP configuration. They can request fresh checks from the execution worker and inspect
the resulting observations. Early fixes may resume the same party in the same scope. The worker
records available model and usage metadata with each dispatch.
