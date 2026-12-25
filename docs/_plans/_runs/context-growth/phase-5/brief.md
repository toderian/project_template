# Brief — context-growth · phase 5 of 6: the reply cap holds for every agent type

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-5/report.md`

## Goal

Make an over-cap subagent reply of any agent type saved whole and asked once for the short form, in armed and dispatch-first sessions.

## This phase

Phase 5 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 5: the reply cap holds for every agent type

Files: `plugins/agents-core/hooks/require-subagent-status.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`,
`plugins/agents-core/skills/subagent-protocol/`, `plugins/agents-core/skills/dispatch-first/SKILL.md`,
`plugins/agents-core/hooks/dispatch-mode.sh`, `plugins/agents-core/hooks/lib/`.

First establish from the hook which condition lets a long reply through today (agent type, no armed run, no
`Report:` path) and state it in the report.

- [ ] The cap and the short form stay as `agents-core:subagent-protocol` defines them.
- [ ] In a session with an armed run that is not done, and in a session where dispatch-first mode is on (the test
  `hooks/dispatch-mode.sh` uses), a reply over the cap from any agent type is saved whole and the subagent is
  asked once for the short form ending `Saved: <path>`. An agent type without the `## Status:` contract is not
  asked for a status line.
- [ ] The second stop always passes. A session that is neither armed nor in dispatch-first mode, a reply under the
  cap, and a harness that sends no agent id are handled as today.
- [ ] `agents-core:subagent-protocol` and `agents-core:dispatch-first` say where the cap applies, in one place
  each.
- [ ] The test for dispatch-first mode is one helper under `hooks/lib/`, used by `dispatch-mode.sh` and
  `require-subagent-status.sh`. `dispatch-mode.sh` exits early on any input that carries an agent id, so its own
  test cannot be called as it is.
- [ ] In a dispatch-first session with no armed run the whole reply is saved in the directory
  `agents-core:dispatch-first` already uses for thread files, or, if it has none, in the session's guard directory.
  If the save fails the reply passes whole: a reply is never lost.
- [ ] A reply that is still over the cap on its second stop is saved whole before it passes, with or without a
  status line.

Checks: `bash plugins/agents-core/hooks/tests/test-hooks.sh`; `python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A5. In an armed session and in a dispatch-first session, a subagent reply over the cap from any agent type
  is saved whole and the subagent is asked once for the short form ending `Saved: <path>`. A reply still over the
  cap on its second stop is saved whole before it passes. Sessions that are neither armed nor dispatch-first are
  handled as today.
- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.

Rule for every file this run writes or commits (plan, briefs, reports, reviews, tests, fixtures): no downstream
repository name, no session id, no transcript text, no private tool name. This repository is public.

## Warning: these hooks run live

`require-subagent-status.sh` and `dispatch-mode.sh` run live in the coordinating session. Every saved state of a hook file or of the helper must pass `bash -n`; edit in small complete steps (write the helper first, then switch each caller in one edit). A syntax error can block every subagent stop or prompt. A missing or broken helper must degrade to today's behaviour: `require-subagent-status.sh` keeps its current rules, `dispatch-mode.sh` exits 0.

## Scope fence

May edit:

1. `plugins/agents-core/hooks/require-subagent-status.sh`
2. `plugins/agents-core/hooks/dispatch-mode.sh`
3. `plugins/agents-core/hooks/lib/` (one new helper file)
4. `plugins/agents-core/hooks/tests/test-hooks.sh`
5. `plugins/agents-core/skills/subagent-protocol/`
6. `plugins/agents-core/skills/dispatch-first/SKILL.md`

Must not touch: `hooks.json`, `hooks.codex.json` (no new hook is wired), the other hook scripts including `hooks/lib/run-open.sh`, `lib/`, `seed/`, `CHANGELOG.md`, `README.md`.

## Why a long reply passes today (state this in the report, after confirming it)

No agent type is exempt from the cap. In `plugins/agents-core/hooks/require-subagent-status.sh`, `cap_check` (lines 72-88) returns early when:

- line 75: the session armed no `state.md` (`armed_states` empty), dispatch-first or not;
- line 76: `stop_hook_active` is true (second stop): a warning, nothing saved;
- line 77: the input has no `agent_id`;
- lines 79-81, 84: the directory, file or marker cannot be written.

A `Report:` path in the dispatch prompt is never read; only a `Report:` line in the reply counts (lines 103-108).

## Lines that decide today

Search: `grep -nE "over_cap|armed_states|cap_check|ACTIVE|SAVED_DIR" plugins/agents-core/hooks/require-subagent-status.sh`

- `over_cap` line 33: more than 1,500 characters or more than 15 lines. Do not change the numbers.
- `armed_states` lines 37-50: reads the session marker; it does not look at `.status`, so a DONE run counts. `armed_roots` (lines 60-67) also uses it for report saving: keep what it returns.
- Saved marker, lines 52-57: a second stop after a send-back passes here without saving a long reply.
- Cap refusal text, lines 85-86: asks for "Status, Verdict, Summary". An agent type without the `## Status:` contract must not be asked for a status line, so the text depends on the type.
- Type switch, lines 91-95: role cards and an empty type need a status; other types get `cap_check` only.
- Status branch ends with `cap_check` at line 135.
- No status on a second stop, lines 140-143: passes, nothing saved. First stop, lines 145-151: status refusal.

`plugins/agents-core/hooks/dispatch-mode.sh`:

- lines 23-26: exits for supervisor, topic, no-owner and peer environment variables and `sdk*` entrypoints;
- line 35: exits when the input carries an `agent_id` or no valid session id, so its own test cannot be called on a SubagentStop input;
- lines 37-39: dispatch, guard directories and the session file `F`;
- `mode_on`, lines 41-47: session file `on`/`off` wins, else `git -C <cwd> config --local agents.dispatch` = `first`;
- `armed`, line 49: marker exists and `<marker>.status` has no `kind=DONE`; callers at lines 71, 94, 100 use `mode_on && ! armed`.

## The shared helper

One new file under `plugins/agents-core/hooks/lib/` (the existing ones are `paths.sh` and `run-open.sh`; they define functions only, and are sourced as `. "$(dirname "${BASH_SOURCE[0]}")/lib/<name>.sh"`). It answers "is dispatch-first on for this session and cwd", including the environment and entrypoint conditions of `dispatch-mode.sh` lines 23-26, so both hooks agree. It does not include the `armed` or `agent_id` conditions. `dispatch-mode.sh` behaves exactly as before.

## Behaviour to build

- Cap applies when: the session armed a run (as `armed_states` finds it today), or dispatch-first is on. The SubagentStop `session_id` is the parent session's, `cwd` comes from the payload.
- Save directory: `<run dir>/replies/<agent-id>-<n>.md` with an armed run (as today). In dispatch-first with no armed run: `.local/threads/` in the checkout of the payload `cwd` (`.local/` is in `seed/gitignore.block`), else the session's guard directory. Use it only if the save cannot dirty the checkout (`git check-ignore`). Keep the no-overwrite loop of line 80. Do not put replies under `subagent-saved/`: the hook deletes old files there.
- Save failure: the reply passes whole, exit 0.
- Second stop: always passes; a reply still over the cap is saved whole first, on all three paths (after the saved marker, status present, no status).
- No `agent_id`: as today.

## Test first

Existing cases: status and report cases from line 1087, cap cases at lines 1247-1281 (`grep -n "Reply cap (P3)\|cap_hook" plugins/agents-core/hooks/tests/test-hooks.sh`), dispatch-mode cases from line 3271. Keep them passing.

`cap_hook` (line 1255) sets only `AGENTS_RUN_GUARD_DIR` and its payload has no `cwd`. New cases must also set `AGENTS_DISPATCH_DIR` to a test directory, set `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1`, and clear the variables that `dm` (line 3277) clears, so a real session mode or environment cannot change a result.

Cases to add, one per mode: armed; dispatch-first by session file; dispatch-first by `agents.dispatch=first`; session file `off` over the git default; neither (unchanged); both armed and dispatch-first (run dir wins); supervisor or `sdk` environment with the session file on (unchanged); second stop long saves, with and without a status line; unlisted agent type is not asked for a status line; save failure passes whole (make the target directory a regular file).

`test-hooks.sh` is heavy. Put the new cases in it, and see them fail and then pass by running only their block: a temporary driver outside the repository that defines `HOOKS_DIR`, `WORKDIR`, `BASH_BIN` and the `check` function (copy it from line 1115) and runs your block. Record the failing output (before the hook change) and the passing output in the report; delete the driver.

## Skill text

`subagent-protocol/SKILL.md`: the "Reply cap" bullet under §"Artifacts as files, verdicts in chat" (line 69 before phase 3; `grep -rn "Reply cap" plugins/agents-core/skills/subagent-protocol`). `dispatch-first/SKILL.md`: one place (`## Rules` at line 29, `## Brief template` at line 57). Each says where the cap applies once; `subagent-protocol` stays the only definition of the cap. Both files stay at or under 18,000 characters.

## Checks

Run yourself:

- `for f in plugins/agents-core/hooks/require-subagent-status.sh plugins/agents-core/hooks/dispatch-mode.sh plugins/agents-core/hooks/lib/*.sh; do bash -n "$f" || echo "FAIL $f"; done` (one file per call: `bash -n` checks only its first file)
- `bash -n plugins/agents-core/hooks/tests/test-hooks.sh`
- your temporary driver for the new block and the existing cap and dispatch-mode blocks
- `python3 scripts/tests/test_codex_compat.py`
- `python3 scripts/build.py --check`
- `wc -m plugins/agents-core/skills/subagent-protocol/SKILL.md plugins/agents-core/skills/dispatch-first/SKILL.md`

Deferred checks (do not run them: list them under `## Deferred checks` in the report; the execution worker runs them):

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`
- `bash scripts/tests/run-all.sh`

## Working rules

- Work only in the phase worktree whose root the dispatch message gives. Do not commit and do not stage; `git add -N` new files.
- BASE is the HEAD of that worktree at dispatch. It is expected to hold phase 1 and the earlier phases; run `git log --oneline -8` and report if it does not.
- Write the report to `docs/_plans/_runs/context-growth/phase-5/report.md` in the main checkout (the dispatch message gives its root), not in the phase worktree. That file is your only write outside the worktree.
- Repo-relative paths only in every file you write: never an absolute worktree path, a system temporary path, a session id or the name of another repository. The repository is public (rule A7 of the plan).
- Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.
- Do not edit outside the scope fence; report NEEDS_CONTEXT instead.
- One module or question per thread. Write findings to the report as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.

Delete: none.
Size: runtime about 50 lines (helper included); tests about 80 lines; skill text a few lines.
Risk: risky: hook configuration is a security surface and the hooks are live; a reply must never be lost.

## Report contract

- Write `## Test plan` first in your report, before code: one row per behaviour in this phase's checklist, the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.
- The report holds the `## Status:` block, files changed, every check you ran with its result, and a `## Deferred checks` list with the exact commands.
- A prompt naming `Report path:`: write the report there and reply in at most 15 lines, ending with the `## Status:` block (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`).

## Open

- DONE runs: the plan says "an armed run that is not done", but the cap today also applies to a DONE run, and unarmed sessions are to be "handled as today". Recommended: leave `armed_states` as it is, so a DONE run is still capped.
- "Dispatch-first mode is on (the test `hooks/dispatch-mode.sh` uses)": `mode_on` alone does not include the environment and entrypoint exits of that script. The brief includes them in the helper.
- "The directory `agents-core:dispatch-first` already uses for thread files, or, if it has none": the plan does not say when it has none. The brief reads it as: no checkout for the `cwd`, or `.local/threads/` not ignored by git.
- A thread in a separate worktree saves under that worktree's `.local/threads/`, which goes away with the worktree. Report it; do not solve it.
