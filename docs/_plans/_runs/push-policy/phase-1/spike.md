# P1 spike result (2026-12-06)

Versions: Claude Code 2.1.337, codex-cli 0.173.0. Probes: throwaway plugin (`PreToolUse` Bash + `UserPromptSubmit`,
logs payload ids, env markers, `ps` ancestor chain, optional refusal) loaded with `--plugin-dir`, `claude -p
--model haiku`, `XDG_STATE_HOME` in a temp dir. Codex: temp `CODEX_HOME` with a `hooks.json`,
`codex exec --dangerously-bypass-hook-trust --yolo -m gpt-6-sol`. Scripts and logs:
`/tmp/claude-1000/s/100253352197/scratchpad/p1-spike/` (`plugin/probe.sh`, `run.sh`, `logs/*.log`).
13 Claude probe sessions (a1-a3, b1, b2, c1-c4, d1-d3, e1) and 3 Codex runs (x1, x-json, x-ask).

## Results

| # | Question | Method | Observed | Conclusion |
|---|---|---|---|---|
| 1a | Claude: PreToolUse `session_id` = UserPromptSubmit `session_id` = `$CLAUDE_CODE_SESSION_ID` in the Bash tool | a3: `printenv CLAUDE_CODE_SESSION_ID` through the Bash tool | UPS sid = PTU sid = tool env = hook env = `-p` result `session_id` (`5a40f19b-...`) | Equal. The merge path may read `$CLAUDE_CODE_SESSION_ID`. |
| 1b | Codex: same, with `$CODEX_SESSION_ID` | x1: tool ran `printenv CODEX_SESSION_ID CODEX_THREAD_ID` | UPS sid = PTU sid = tool `CODEX_SESSION_ID` = `CODEX_THREAD_ID` (`01a24ac4-...`). The hook's own env has NO `CODEX_SESSION_ID` (empty); only the Bash tool env has it. | Equal for payload and tool env. A hook must read the payload, not env. A Codex run started from Claude inherits the outer `CLAUDE_CODE_SESSION_ID` (seen in the Codex hook env): never read it inside Codex. |
| 2a | Foreground subagent: session id seen by its PreToolUse | b1: Agent tool, subagent ran `printenv` | PTU `session_id` = PARENT's id; `agent_id=ad665ada0d4f80bd9` set; ancestor PID = parent's; tool env id = parent's | Same session id, same ancestor. Only a non-empty `agent_id` marks the subagent. |
| 2b | Background subagent | b2: `run_in_background` | PTU `session_id` = parent's, `agent_id=a9969bb235fc7c7cf`, same ancestor. | Same as 2a. |
| 2c | `<task-notification>` prompt | b2 | When the background agent ends, the harness fires UserPromptSubmit with prompt `<task-notification>...` in the PARENT session (agent `-`). | A pending-yes hook sees this as a non-yes prompt. See P3 changes. |
| 2d | `dispatch-first` thread, Codex subagent | not tested: needs a dispatch-mode repo setup / an interactive Codex multi-agent run beyond the probe budget | The `agent_id` field as used by `dispatch-mode.sh:14-16` is the field the subagents above carried. | Treat as 2a/2b. |
| 3a | Ancestor PID: PreToolUse vs UserPromptSubmit in one session (Claude) | all probes: nearest `claude` in `ps -o ppid=,comm=` chain | Same PID in both (a3: 772332 both; every probe's UPS and PTU agree). The hook is `sh -c` -> `claude`, so the nearest ancestor is 2 levels up (the `sh` is the first entry, comm `sh`). Subagent hooks also report the parent's PID. | Works. Match on the comm `claude`, skipping `sh`. |
| 3b | Same, Codex | x1 | UPS and PTU both `800644:codex`; the hook is a direct child of `codex`. | Works. |
| 3c | Different for a `claude -p` child | every probe was a `claude -p` child of this thread's own `claude` (3185800) | Each probe's nearest ancestor is its own `claude` PID (e.g. 772332), never 3185800. | Differs. |
| 3d | Different for `claude --resume <id>` | e1: `claude -p --resume 5a40f19b-...` (non-interactive) | Resumed child carries the SAME `session_id` as the original and a NEW ancestor PID (794791 vs 772332). | Differs. So session id alone does not bind; the ancestor PID does. |
| 3e | `codex exec resume <id>` | not tested: budget; expected to start a new `codex` process like 3d | | Not verified. Bash-hook deny of `resume` stays optional. |
| 4a | `deny` exit 2 under default mode | c1 | Blocked. stderr text (`PARKED: probe exit2 refusal`) reaches the agent verbatim, prefixed `PreToolUse:Bash hook error: [<cmd>]:`. | Blocks. |
| 4b | `deny` JSON `permissionDecision` under default | c2 | Blocked. The reason (`PARKED: probe json deny`) reaches the agent verbatim after `PreToolUse:Bash hook error:`. | Blocks. |
| 4c | Both under `--dangerously-skip-permissions` | c3, c4 | Both still block, reasons reach the agent. | Deny holds under bypass. |
| 4d | `ask` | d1 (`-p`, default, allowed tool), d3 (`-p`, default, no allow), d2 (`-p`, `--dangerously-skip-permissions`) | In all three `-p` runs the command did not run; the agent saw `PARKED: probe ask` as a tool error. Under bypass it also blocks. | In `-p`, `ask` acts as a deny with the reason. Interactive prompt: not tested (no tty; harness prompt is cut from 1.28.0). |
| 4e | Codex `deny` (JSON) under `--yolo` | x-json | Blocked: `Command blocked by PreToolUse hook: PARKED: probe json deny`, reason reaches the agent. | Blocks. |
| 4f | Codex `ask` under `--yolo` | x-ask | `hook: PreToolUse Failed`, and the command RAN (`PROBEME` printed). | Codex does not support `ask`: it fails open. Never emit `ask` to Codex. |
| 5 | Env vars marking a no-owner session | all probes | `claude -p`: `CLAUDE_CODE_ENTRYPOINT=sdk-cli`. Codex exec (started from Claude's shell): `CLAUDE_CODE_ENTRYPOINT=cli` inherited from the outer session (so no usable marker); `AT_PEER_DEPTH`, `AGENTS_NO_OWNER_INPUT`, `AGENTS_SUPERVISOR`, `AGENTS_SUP_TASK` all empty (nothing set them in my probes). | `grants.py:254` `startswith("sdk")` catches `claude -p` (`sdk-cli`). A plain `codex exec` carries NO no-owner marker of its own; only `AT_PEER_DEPTH`/the `AGENTS_*` vars set by the repo's drivers do. Interactive Codex or an interactive Claude entrypoint (`cli`) was not run (no tty). |
| 6 | Contradictions | | See below. | |

## Refusals recorded (not worked around)

The repo's own `block-dangerous-git.sh` refused four of my Bash commands: "a command run from a variable next to a
merge word (merge, pr, api, graphql, gh)". Each held a `$VAR/script ...` call plus words from the harness text. I
did not bypass it: I created files with the Write tool and re-ran with literal script paths. Harness side, with
`-p` and a restricted allow list, the command `echo "$CLAUDE_CODE_SESSION_ID"` was rejected before running ("A
variable in this command can't be checked before it runs"), so the probes used `printenv NAME`.

## What P3 must change

1. A subagent does NOT carry another session id. The plan text "A subagent ... or any session whose id cannot be
   matched makes `ask` act as `deny`" cannot detect a subagent by id or by ancestor PID (both equal the parent's).
   P3 must test a non-empty top-level `agent_id` in the PreToolUse payload and make `ask` act as `deny`
   (`PARKED:` with no entry) there. Otherwise a subagent could consume the parent's one-use grant, or write a
   pending entry the owner's yes would then release for a subagent's push.
2. `<task-notification>` prompts reach UserPromptSubmit as ordinary prompts in the parent session. "Any non-yes
   prompt deletes the entry" would delete a pending entry whenever a background task finishes. P3 must let
   prompts that start with `<task-notification>` (and other harness-injected tags, if seen) leave the pending
   entry alone.
3. Never emit `ask` toward Codex: it fails open (command runs). The `ask` rule acts as `deny` (`PARKED:`) in
   Codex always; the base flow already does this, make it explicit with a test.
4. Resume: `claude --resume` keeps the session id and changes the ancestor PID, so the ancestor binding in B2 is
   needed and works (Claude). Codex resume not verified: keep the resume-flag deny in the Bash hook for
   `codex ... resume`, or verify `codex exec resume` in P3's live check.
5. Match the ancestor by comm `claude`/`codex` and skip the `sh` between hook and harness (Claude hooks run via
   `sh -c`; Codex hooks are a direct child). A walk that takes the first parent would record the short-lived `sh`.
6. Hooks read `session_id` from the payload. Codex hook env has no `CODEX_SESSION_ID`; the Bash tool env does, so
   `at pr merge` (a Bash-tool process) can read `$CODEX_SESSION_ID`/`$CLAUDE_CODE_SESSION_ID`, but a hook cannot.
   In a Codex run started from Claude's shell, `CLAUDE_CODE_SESSION_ID` is the outer session's: prefer
   `CODEX_SESSION_ID` when the harness is Codex.
7. No-owner test: add nothing for `claude -p` (`sdk-cli` is caught). A bare `codex exec` has no marker; rely on
   the drivers' `AT_PEER_DEPTH`/`AGENTS_*` vars, and note the gap (a Codex session started by hand is treated as
   owner-present, as today).

## Not tested

- Interactive (tty) sessions: hook `ask` prompt, `UserPromptSubmit` from typed input (only `-p` prompts and
  harness task-notifications observed).
- `dispatch-first` thread with `dispatch-mode.sh`, Codex subagents, `codex exec resume`.
- A second resumed child under Codex; `claude --resume` interactive.
- Hook behaviour with a real `claude` entrypoint other than `sdk-cli` and Codex `cli`.
