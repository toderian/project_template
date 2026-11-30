## Status: DONE_WITH_CONCERNS
## Verdict: PASS
## Findings: 4 (C:0 I:2 M:2)
Report: docs/_plans/_runs/run-cost-and-owner-signal/final-review-1.md

1. [I] plugins/agents-core/skills/execute-plan/SKILL.md:217-224: the Codex fallback is gone, and Codex runs get no handoff and no owner notice. The old text said: use the harness's clear or new-session command, else run `at task run` in the background and end on `Run: WAITING`. The new text says to end on `Run: HANDOFF`, and that "Without a supervisor the owner is notified". Failing case: on Codex, `at run-guard arm` exits 3, because there is no `CLAUDE_CODE_SESSION_ID` (at.py:1479-1495). So there is no marker and no `.ctx`, and context-guard.sh never fires; `last_context` also returns None for a rollout. The turn then ends on `Run: HANDOFF`, nobody is notified, and nothing starts a fresh session. runtime-codex.md does not mention this gap.
2. [I] plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py:128,170-176: the generated brief still starts with ``Report path: `…/report.md` `` and tells the implementer to write `## Test plan` "first in the report, before code". The brief's own rule says that a `Report path:` means "write the report there". Failing case: the implementer writes report.md early with only the test plan. require-subagent-status.sh writes with `set -C`, so it never overwrites that file and the final reply is dropped. The orchestrator's check ("Check the file exists", SKILL.md:248) then accepts the stale, partial report.
3. [M] plugins/agents-core/hooks/require-subagent-status.sh:17: a reply corrected after a send-back is never saved, because `stop_hook_active=true` exits before the save. The fallback in SKILL.md:249 and runtime-claude.md:61 only covers a background agent's output file. A foreground agent's corrected reply has no documented recovery that avoids retyping it.
4. [M] plugins/agents-core/seed/statusline.sh:130: the indicator depends on `command -v at`. Where the plugin's `bin/` is not on the status line's PATH, `at` can resolve to POSIX at(1) (shipped by default on macOS). That command fails quietly (`|| true`), so the indicator never appears and nothing says why. This fails safe, but the test only covers a PATH that has the plugin's `at`.

## Evidence
- Tests: test-hooks.sh 432/0 and test-at.sh 420/0, both run.
- Revert check: reverting the code fails these tests, so they test real behaviour:
  - the ASK cksum key and the dedup;
  - the `.ctx` write, the brief refusal and the HANDOFF letthrough, each with and without the supervisor;
  - the Report-save refusals (`..`, symlink, existing file, state.md);
  - the run_watch HANDOFF never-restart case (a reverted run_watch would put the restart argv in the test's output).
- Order of the Stop branches in run-guard.sh:173-213:
  - EMPTY comes first, then supervised HANDOFF, then unsupervised HANDOFF (needs `.ctx`), then park, then the declared stop.
  - DONE and missing-state are decided before all of these.
  - `ends_on_handoff` still rejects a BLOCKED or GAVE_UP declared anywhere in the message. No order conflict.
- Fail-open:
  - context-guard.sh exits 0 when: supervised, the string prefilter does not match, no guard dir, no jq, no marker, DONE, no transcript, `at` exits non-1, or a timeout (124).
  - The `.ctx` write failure is silent (line 58).
  - The report save checks `cd -P` against the root plus `docs/`, and failures are swallowed.
- Cost: an ordinary Bash or Write call costs one bash plus a `case` match. The PostToolUse prefilter matches the whole payload, so the output of `git log` can reach jq. That only adds cost; the grep at line 50 stops anything further.
- Harness: hooks.json and hooks.codex.json register the same pre and post entries. On Codex the path is inert by design, which is finding 1.
- Docs: run-state.md:106-124, execute-plan step 5 and subagent-protocol agree with each other. Only findings 1 and 2 contradict.
- Consequences:
  1. Callers: `_transcript_usage` and `worker_usage` were refactored onto `_usage_of` and `_context_of`, with the same outputs (sup_digest tests pass). `_run_guard_clear` now also removes `.ctx`, called from arm and disarm. `printable` is applied only to output.
  2. Helpers:
     - `marker_stop` returns None on OSError.
     - `run_guard_done` exits early.
     - `notify_owner` is detached, so its exit code is never seen.
     - `marker_rows` rejects side files by content, so `.ctx` holding only digits gives [].
  3. New paths:
     - `.ctx` (digits, umask from the guard dir), notify ASK and HANDOFF (key = cksum, never raw text);
     - report .md files only under `docs/*/_runs` and never clobbered;
     - the status line and `at task status` print printable-only text.
  4. Same invariant: a stale `.ctx` on an old session after `/clear` is harmless, because a new session id means a new marker. A same-session auto-compact keeps refusing briefs until re-arm, and that is documented.
  5. Failure paths: no message text goes into notify keys. GAVE_UP still never relays the message. `.status` text is cut to 300 ASCII characters.
  6. Inputs that make each check fail:
     - an unsupervised HANDOFF without `.ctx` must be sent back, and is;
     - `docs/_plans/_runs/x/../x/…/up.md` and a symlinked `_runs/y` must be refused, and are;
     - a reverted run_watch would restart a dead HANDOFF session, and the test catches it.