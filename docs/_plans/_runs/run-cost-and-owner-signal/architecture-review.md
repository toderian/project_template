## Status: DONE_WITH_CONCERNS
## Verdict: REVISE

Scores: Assumption audit 2 · Scope creep 3 · Existing solutions 2 · Minimalism 3 · Uncertainty 2. Composite 2.4. No axis is at 1, so the mapping gives REVISE.

**Claims that hold:**
- `run-guard.sh` lets `Run: BLOCKED` through while rows are open. The notify key is `cksum "$kind $text"`. Tests for both already exist at `hooks/tests/test-hooks.sh:868` and `:986-992`.
- The PreToolUse input carries `agent_type` for subagent calls (hooks docs, "Common input fields"). For a plugin agent the value is scoped, `agents-core:reviewer`, not the bare name.
- The SubagentStop input carries `last_assistant_message`, `agent_type` and `stop_hook_active`.
- `at lease run` exists (`lease.py:185`). When the lease is held it exits 3 at once and does not wait.
- `worker_usage` can share a tail reader. It reads whole transcripts anyway for `ieq`, so the tail reader helps only the hook.

**Issues (evidence):**
1. **Phase 3 hooks the wrong event.** A Stop hook fires only when a turn ends. A model that goes from phase to phase in one turn never stops, which is likely how the 48 compactions happened. Also, "a phase just committed" is never a stop that `run-guard.sh` lets through: with rows still open it exits 2. The supervisor solves this mid-turn with a PostToolUse Bash hook (`hooks/sup-note.sh`). A PostToolUse check after a `git commit` is the seam that matches "do not start a new phase".
2. **Phase 3 collides with the supervisor.** `sup_event.py:74` refuses a HANDOFF unless `sup_watch` set `context_note`. If the hook sends its own note to a supervised worker, `supervisor_handoff` fails. The new HANDOFF branch then writes `kind=HANDOFF` and tells the owner to `/clear`, while the supervisor's watcher never starts a fresh session.
3. **Phase 4 breaks `at task run`.** `task_run.py:96 card_body` sends `agents/reviewer.md` as the system prompt. It runs reviewers with `--disallowedTools Edit,Write,...` (`:233`) and parses findings out of the reply (`:841`, `findings(reply)`). A reply that holds only the status block empties `open_findings`, so fix rounds go wrong. `task_run.py` is not in Phase 4's file list.
4. **Phase 1's stop line defeats its own dedupe.** "The text names the running jobs" puts the jobs in the hashed text. Every change in the job list then sends the same question to the owner again.
5. **The D1 `--watch` branch is new restart logic that does not fit `run_watch`.** `run_watch` restarts only a dead session, with `claude --resume`, which brings the full context back. Starting a fresh headless session while the interactive one is still alive gives two writers on one `state.md`.
6. **The Order section is wrong.** Phases 1 and 2 both edit `at.py` and `execute-plan/SKILL.md`. Phases 4 and 5 both edit `SKILL.md`. In fact every phase from 1 to 6 edits `SKILL.md`. A serial run is still fine; the stated reason is not.
7. **The Codex constraint is wrong.** The generated `hooks/hooks.codex.json` has `Stop` and `SubagentStop`, and `require-subagent-status.sh` says Codex delivers its exit 2. So on Codex the context guard runs and the Report check sends back a reviewer whose sandbox cannot write. Both must fail open there.
8. **The D2 risk text overstates the fence.** Reviewers already have unfenced `Bash` (`agents/reviewer.md` tools), so a Write fence bounds nothing. Two smaller gaps: `Write` must also come out of `disallowedTools`, and the fence must match `^(agents-core:)?(reviewer|plan-critic|security-auditor)$`.
9. **Phase 2 misses existing code.**
   - `task_run.State` already parses `state.md`.
   - `task_report` already builds a "Needs you" section.
   - Globbing `docs/tasks_manager/_runs/*/state.md` misses runs kept beside a plan, such as this one under `docs/_plans/_runs/`. The `state` lines in the run-guard marker do point at those.
   - The status line would start `at` as a new python process on every refresh. It should first check that the marker exists, inline.
10. **Phase 1 changes what other code sees.**
    - `run_watch`: a `BLOCKED` stop of a dead session makes the watcher exit, where `WAITING` lets it restart the session, so the change disables restarts while jobs are running.
    - Under a supervisor, `sup_signal` records a `stopped` event while jobs are still running.

## Architecture verdict: REVISE
## Blocking findings: 4
- Phase 3's guard sits only on Stop, so a run that never ends its turn never meets it. It also needs a "phase committed" stop that run-guard does not let through.
- Phase 3 must skip both the guard and the new HANDOFF branch when `AGENTS_SUPERVISOR` is set; otherwise it breaks `sup_event`'s `context_note` rule.
- Phase 4 breaks the parsing of reviewer replies in `task_run.py` (`card_body` plus `findings(reply)`), and that file is not in scope.
- Phase 1's stop text includes the job list, which defeats the cksum notify dedupe.
## Required plan changes:
- Phase 3: put the check in a PostToolUse Bash hook that runs after `git commit` (the `sup-note.sh` pattern). Keep the Stop path only for `WAITING`. Say whether a context send-back adds to `.count`/`MAX_SENT_BACK`.
- Phase 3: when `AGENTS_SUPERVISOR` is set, skip both the context guard and the unsupervised HANDOFF branch, and add a test for that.
- Phase 3: add a test where `last_context` gets a Codex rollout transcript and returns None, so the guard fails open.
- Phase 3 / D1: cut the `--watch` fresh-session branch and only notify. Remove `run_watch.py` from the file list.
- Phase 4: apply the report-file rule only when the brief names `Report:`. Add `task_run.py` to the file list with a test showing that `at task run` replies still carry findings.
- Phase 4: name the fence's hook file and the `hooks.json` entry. Match the scoped `agent_type`. Remove `Write` from `disallowedTools`. Rewrite the risk line to admit that Bash stays unfenced.
- Phase 4 Codex: say what happens when the report file cannot be written (accept the reply as the report; no send-back).
- Phase 1: the `BLOCKED` line holds the question only; running jobs go on a separate line. Say what happens under a supervisor and how `run_watch` treats `BLOCKED` while jobs run.
- Phase 1 checks: drop the duplicate BLOCKED/dedupe tests, which `test-hooks.sh:868` and `:986-992` already cover.
- Phase 2: reuse `task_run.State`. Also read the marker's `state` paths. In `statusline.sh`, test that the marker exists before calling `at`.
- Phase 5: say what to do when `at lease run` exits 3 (retry it in a shell wait loop, never by messaging), and give the `--ttl` for long jobs.
- Order and Constraints: correct which files the phases share, and correct the claim that Codex has no SubagentStop or Stop.

Key files:
- /home/vi/work/repos/project_template/plugins/agents-core/lib/task_run.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/sup-note.sh
- /home/vi/work/repos/project_template/plugins/agents-core/lib/sup_event.py
- /home/vi/work/repos/project_template/plugins/agents-core/hooks/hooks.codex.json

Sources:
- [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)
