# P3 live check (2026-12-06), uncommitted working tree on master ba5e0bf

Setup: Claude Code 2.1.337, `claude -p --model haiku --plugin-dir <repo>/plugins/agents-core`, installed
`agents-core@agents-template` switched off with `--settings` (otherwise the 1.27.1 hook answers first). Codex
codex-cli 0.173.0, normal `~/.codex` home (no credential copied), `--yolo --dangerously-bypass-hook-trust`, hook
loaded with `-c hooks.PreToolUse=[...]` through a logging wrapper (project `.codex/hooks.json` is "untrusted
project-local configuration" and is not loaded). The owner's installed 1.27.1 Codex hooks still run in that home.
All sessions: `XDG_STATE_HOME=<scratchpad>/p1-spike/p3/xdg`. Remotes: a bare local repo; the hub repo's origin is
`https://example.invalid/...`. Scripts: `/tmp/claude-1000/s/100253352197/scratchpad/p1-spike/` (`fx.sh`, `scen2.sh`,
`scen6.py`, `run3.sh`, `runx.sh`, `wrap.sh`; logs in `p3/logs/`).

## Blocker for the rule-writing scenarios

The repo's own fence refused every way I had to put a rule or hub marker in the store:
`PreToolUse:Write ... block-write-sensitive.sh: BLOCKED: refused to write to the owner-grant store
'.../p3/xdg/agents-template/grants/rules-ask.json'`, and a Bash command that only mentioned the path
(`.../agents-template/grants`) was refused too. The store path always ends in `agents-template/grants`
(`grants.py:48`, no override), and `at grant rule` / `at grant hub` are owner commands. I did not work around it
(a script doing the write would be the same act). So scenarios with a rule value other than the built-in default
are NOT RUN. Everything below uses the defaults (`push master|main|develop = ask`, `push * = allow`, `merge * = ask`).
Smallest decision: the owner runs `at grant rule` / `at grant hub` under the temp `XDG_STATE_HOME` (or exempts the
scratchpad store from the fence), then the allow/deny/hub rows can be run with the same scripts.

## Scenarios

| # | Scenario | Result | Decisive output |
|---|---|---|---|
| 1a | `claude -p`, `ask` (default) push to master | PASS | `PARKED: 'git push origin master': git rule (default push master) asks the owner ... No owner can answer in this session (a subagent, a headless or peer run)`; bare remote has no master; no pending file |
| 1b | rule `allow` pushes master | NOT RUN | rule write fenced. Related: `git push origin feat` (default `* = allow`) went through: `* [new branch] feat -> feat` |
| 1c | rule `deny` gives `BLOCKED:` | NOT RUN | rule write fenced (a `BLOCKED:` for a force push was seen, see 1d) |
| 1d | force push denied | PASS (default, not under `allow`) | `BLOCKED: 'git push --force origin feat': force push is never allowed.` In `git_rules.check` a force push returns deny before any file read, so `allow` cannot change it; not run live |
| 2 | pending and yes, fixtures in a real `claude -p` Bash call (ancestor = real `claude`; sdk entrypoint unset to simulate an owner-present session) | PASS | A `rc=2 PARKED:` and `pending/s1.json` written; B unrelated prompt: pending gone; C `<task-notification>` prompt: pending stays; D yes from session s2: nothing recorded, pending stays; E yes from s1: `Recorded: one-use yes for push|<remote>|master` and `yes/s1.json`; F retry `rc=0`, yes file gone; G second retry `rc=2 PARKED:` and pending again |
| 3 | subagent (`agent_id` set) under ask | PASS | `rc=2 PARKED: ... No owner can answer ... the parent session pushes it.`, no pending file for that session; with parent's pending+yes present for s1 the subagent retry still got `rc=2`, and the parent's retry then passed `rc=0` (yes not consumed by the subagent) |
| 3b | no-owner session (`CLAUDE_CODE_ENTRYPOINT=sdk-cli` restored), ask | PASS | `rc=2 PARKED:` with the no-owner text, no pending file |
| 4a | Codex `--yolo`, `ask` push to master | PASS | hook log: `rc=2`, `stdout=[]`, `stderr=[PARKED: 'git push origin master': git rule (default push master) asks ...]`; the agent saw `Command blocked by PreToolUse hook: PARKED: ...`; stdout empty so no `permissionDecision` and no `"ask"` was emitted |
| 4b | Codex `deny` push | NOT RUN | rule write fenced |
| 4c | `codex exec resume <id>` inside a Bash call | PASS | `BLOCKED: 'codex exec resume 0000...' resumes a Codex session (a resumed child keeps this session's id).` (hook log `rc=2`). The text adds an unrelated sentence about grants (the shared `deny_grant` suffix) |
| 4d | `timeout 5 codex exec resume <id>` (known gap) | GAP CONFIRMED | hook log `rc=0`, stdout and stderr empty; the command ran (codex child started, exited 1 "No prompt provided via stdin") |
| 5 | hub push to `main`, force push on hub | NOT RUN | hub marker is a store write, fenced |
| 6 | merge path, `merge_rule()` and `session()` under the temp store | PARTIAL | `merge_rule('https://github.com/o/r/pull/3','main')` gives `('ask', 'default merge *')`; allow/deny NOT RUN (rule write fenced). `session()`: none gives `''`; only Claude id gives `claude-id`; both set gives `codex-id` (PASS: `CODEX_SESSION_ID` wins) |
| 7 | process names | PASS | `ps -eo pid,comm` lists the processes as exactly `claude` and `codex` (also in every probe's ancestor chain, e.g. `772332:claude`, `800644:codex`) |
| 8 | unresolvable forms read the `"*"` entry | PARTIAL | With `"*"` at its default (master ask): `git -c remote.origin.pushurl=https://example.invalid/x/y.git push origin master`, `GIT_DIR=<work>/.git git push origin master` and `cd <other> && git push origin master` each gave `rc=2 PARKED: ... git rule (default push master)`; `git push origin feat` gave `rc=0`. The deny variant of `"*"` was not run (fenced); the key shown (`default push master`) is the `*`/default entry, not a repo entry |

## FAILs

None observed. Gaps and notes to carry into the CHANGELOG or P4:
- `timeout 5 codex exec resume ...` is not refused (known gap, confirmed).
- Rows 1b, 1c, 4b, 5, 6 allow/deny, 8 deny: NOT RUN, see Blocker.
- In a first attempt the Codex run used the owner's installed 1.27.1 hook: it still answers `push to protected branch
  'master' needs the owner ... release push <X.Y.Z>` until the plugin is updated; a Codex session started from the
  repo's own project config does not load project hooks without `codex exec --trust` (which edits `~/.codex`,
  not done).
- The model in the `scen2.sh` run executed the script twice; both runs began from whatever the first left, and the
  second output matched the first.
