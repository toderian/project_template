# Run guard in Codex

Date: 2026-12-01. Owner: "we should adapt it to codex as well".

## Why + scope

In a RedMesh Codex session, `at run-guard arm` exited 3 with "this harness exposes no session id
(CLAUDE_CODE_SESSION_ID)". Codex then reported that it decided to stop. The guard only works in Claude
Code, so an execute-plan run in Codex can end its turn mid-run.

Facts checked live on codex-cli 0.172.0 (2026-12-01, scratch `CODEX_HOME`, `codex exec`):

- Shell commands get `CODEX_SESSION_ID`, equal to `CODEX_THREAD_ID`.
- The Stop hook payload's `session_id` is that same id. Its keys are `cwd`, `hook_event_name`,
  `last_assistant_message`, `model`, `permission_mode`, `session_id`, `stop_hook_active`,
  `transcript_path` and `turn_id`. These are the keys `run-guard.sh` already reads.
- A Stop hook that exits 2 with a reason on stderr makes Codex continue the turn. A test hook blocked
  once, and the model then ran the command named in the reason.
- `hooks.codex.json` already runs `run-guard.sh` on Stop and `context-guard.sh` on PreToolUse.
- A Codex rollout records context as `event_msg` / `token_count` with
  `info.last_token_usage.input_tokens`. `sup_digest.last_context` reads only the Claude transcript
  format and returns None for a rollout, so the context guard fails open.

The hook side therefore works already. The gap is in `at`: arming, and reading the context.

**In:**
1. One helper gives the harness session id: `CLAUDE_CODE_SESSION_ID`, else `CODEX_SESSION_ID`. It is used
   by `at run-guard` (`arm`, `status`, `disarm`, `context`), `lease.py` (the lease owner's session) and
   `sup.py:295` (refuse `--allow-claude-files` inside any agent session, a Codex one too).
2. `at run-guard arm --watch` in a Codex session exits 2 with one line: the watchdog restarts only Claude
   sessions; arm without `--watch`.
3. `sup_digest.last_context` also reads a Codex rollout. Context = `last_token_usage.input_tokens` of
   the last `token_count` event. The context budget and the `Run: HANDOFF` flow then work in Codex.
4. Docs: `runtime-codex.md` §Hooks drops "exits 3 here" and describes the guard and the budget in
   Codex. The execute-plan SKILL.md step 3.4 line about exit 3 stays (other harnesses), and CHANGELOG.

**Out:**
- A Codex watchdog restart (`codex exec resume`). It is a separate feature with its own trust and
  permission questions. Item 2 makes the gap explicit.
- The supervisor (`sup_ask`, `sup_workers`, `at sup`). Its workers are Claude sessions.
- `peer.py`'s `--from` detection (it already needs `--from codex`, as documented).
- Interactive Codex hook trust (`/hooks` after `at update`). Without trust the guard does not run in an
  interactive session. That is documented, not changed.

**Success:** in a live interactive or `exec` Codex session, `at run-guard arm <state.md>` exits 0. A turn
that ends without a `Run:` line is sent back. A turn that ends on `Run: BLOCKED …` stops. `at run-guard
status` shows the session. Past the budget, the context guard refuses `at task brief`.

## Existing solutions

- `run-guard.sh`, `run-open.sh` and `context-guard.sh` already take every input from the hook payload.
  No change is needed there; the plan only adds tests with a Codex-shaped payload.
- `at run-guard --session ID` exists. The helper only changes the default.
- `task_report.marker_stop` and the `.status` format are harness-neutral.
- No Codex docs page documents `CODEX_SESSION_ID`. The binary sets it, and the live probe shows it. Risk below.

## Execution

- **Peer implementer: Codex.** The owner asked for it: "could you update the plan to use codex
  implmeenters, so we economize claude usage". The run's `state.md` gets `implementer: codex` and a
  `Decision:` line quoting those words.
- **Dispatch.** Each phase brief, and each fix round, goes through
  `plugins/agents-core/bin/at peer run --from claude --role implementer --state <state.md> --phase N --brief <brief> --out <report>`.
  Use the repo's `bin/at`, not the installed 1.20.0 one: only the repo copy passes
  `--dangerously-bypass-hook-trust` (dd97fbd), so the guards run inside the writable Codex peer.
  Never start `codex exec` by hand.
- **Claude's side, kept small:**
  - write the briefs;
  - run the live checks (they start `codex exec` probes, which the peer must not do);
  - run `run-all.sh`;
  - review natively: one `reviewer` per phase, plus a `security-auditor` on phase 1 because it touches
    `sup.py`'s refusal;
  - commit;
  - run the final unanchored review.
- **Cap.** 4 counted peer runs per phase (`at peer run` exit 5). After that, rule on the open findings.
  Do not implement natively unless the owner says so.
- **Briefs** name the scope fence per phase:
  - Phase 1: `lib/at.py`, `lib/lease.py`, `lib/sup.py`, the helper's home if new, `scripts/tests/test-at.sh`,
    `scripts/tests/test_lease.py`, `plugins/agents-core/hooks/tests/test-hooks.sh`.
  - Phase 2: `lib/sup_digest.py`, its test, a fixture, `test-hooks.sh`, `runtime-codex.md`, `CHANGELOG.md`.
- **Who runs what.** The peer runs only the tests for the files it touched; the live check is Claude's.

## Minimal path

Two phases, in order.

### Phase 1: arm and hold the turn in Codex

Shape: one helper (≤ 10 lines) and 4 call sites switched to it; `--watch` refusal ≤ 5 lines; tests
≤ 60 lines; no new file unless the helper needs a home that `lease.py` can import without pulling in `at.py`.

- [x] Session helper: `CLAUDE_CODE_SESSION_ID`, else `CODEX_SESSION_ID`, else "". Use it in
      `at.py` `cmd_run_guard`, `lease.py:70` and `lease.py:153`, and `sup.py:295`. The exit-3 message
      names both variables.
- [x] `arm --watch` with only `CODEX_SESSION_ID` set: exit 2, one line, no marker written.
- [x] Tests:
  - [x] `test-at.sh`: arm, status and disarm with only `CODEX_SESSION_ID` set.
  - [x] `test-at.sh`: `--watch` is refused in Codex.
  - [x] `test-at.sh`: the exit-3 message when neither variable is set.
- [x] `test-hooks.sh`: `run-guard.sh` with a Codex-shaped payload (the keys above, including `turn_id`).
      It must block a turn with no `Run:` line and pass `Run: BLOCKED x`.
- [x] `test_lease.py`: the lease records the Codex session.
- [x] Live check, scratch `CODEX_HOME`, hooks bypassed for the run:
  - [x] `codex exec` is asked to arm a scratch `state.md` with one open row, then reply "done". The guard
        must send it back at least once. It must stop once the reply ends on `Run: BLOCKED test`.
  - [x] Record whether a Codex subagent's stop reaches `run-guard.sh` with the parent's `session_id`.
        If it does, an armed guard could hold a subagent. Fix it in this phase, using the payload's
        `hook_event_name` or a payload field that marks a subagent.

Acceptance:
- In a Codex session, `at run-guard arm` exits 0 and `status` shows the targets.
- The live run is sent back at least once without a `Run:` line, and stops on `Run: BLOCKED`.
- `arm --watch` in Codex exits 2 and writes no marker.
- `at sup … --allow-claude-files` is refused inside a Codex session.

### Phase 2: context budget from a Codex rollout, docs

Shape: `sup_digest.py` +≤ 25 lines; one fixture rollout of ≤ 10 lines; docs ≤ 12 lines.

- [x] `last_context`: when a line is a Codex `event_msg` of type `token_count`, return
      `info.last_token_usage.input_tokens`. Read backwards, as it does now. Claude parsing stays the same.
- [x] `test_sup_digest.py` (or the existing context tests): a Codex rollout fixture gives the last
      `input_tokens`. A rollout with no `token_count` gives None.
- [x] `test-hooks.sh`: `context-guard.sh` with a Codex payload, a rollout past the budget and an armed
      marker refuses `at task brief`.
- [x] `runtime-codex.md` §Hooks: the guard and the budget work in Codex once the hooks are trusted;
      `--watch` is not supported; past the budget the run ends on `Run: HANDOFF` as in Claude.
- [x] CHANGELOG under Unreleased.

Acceptance:
- `at run-guard context --transcript <codex rollout>` exits 1 past the budget and 0 under it.
- The docs no longer say the run guard exits 3 in Codex.

Checks for both phases: `bash scripts/tests/run-all.sh`, plus the phase 1 live check.

### Phase 3: autocompact instead of handoff

Added 2026-12-01 by the owner: "then we should configure that in project template too", "add it to our
plan, we will release it too".

Why: the seed `.claude/settings.json` sets `"autoCompactWindow": 300000` (931b148), but the run guard's
budget defaults to 150k (`at.py:1478`). The budget always trips first, so the orchestrator stops at a phase
boundary on `Run: HANDOFF` and waits for the owner. Compaction would have handled it, because `state.md` is
the resume source either way. The guard is also sticky: while `<session>.ctx` exists, `context-guard.sh pre`
refuses `at task brief` until a re-arm, even after `/compact` brought the context back down.

Out: changing the 300k window; the supervisor's own budget (`sup_watch.CONTEXT_BUDGET`); writing the Codex
compaction key (`model_auto_compact_token_limit`). `at init` does not write `.codex/config.toml`, so a
docs note is enough.

Shape: `at.py` +≤ 20 lines; `context-guard.sh` +≤ 12 lines; tests ≤ 60 lines; docs ≤ 15 lines.

- [x] `_run_guard_context`: when `git config agents.contextBudget` is unset and the session repo's
      `.claude/settings.local.json` or `.claude/settings.json` sets `autoCompactWindow` (any value), the
      budget is 0 (off). An explicit `agents.contextBudget` wins. Without a window, the 150k default stays.
- [x] `context-guard.sh pre`: while `.ctx` exists and the command opens a brief, run `at run-guard context`
      (same timeout as `post`). Exit 0 (under budget or unknown) removes `.ctx` and allows the brief.
      Exit 1 refuses as today and rewrites `.ctx`.
- [x] Tests:
  - [x] `test-at.sh`: budget off with `autoCompactWindow` set and no `contextBudget`; on with an explicit
        `contextBudget`.
  - [x] `test-hooks.sh`: `pre` allows the brief and deletes `.ctx` when the transcript is under budget;
        refuses when over.
- [x] Docs:
  - [x] execute-plan SKILL.md step 5 "Context budget": compaction is the default where `autoCompactWindow`
        is set; HANDOFF is the fallback for an explicit budget; after a compaction, re-read `state.md`
        before the next row.
  - [x] `context-guard.sh` note text: offer `/compact` as an alternative to a fresh session.
  - [x] README §autoCompactWindow, and `runtime-codex.md` (the Codex key).
  - [x] CHANGELOG under Unreleased.

Acceptance:
- In a seeded checkout with no `agents.contextBudget`, an armed run past 150k never gets the handoff note.
- With `git config agents.contextBudget 150000`, the note appears as today.
- After `/compact` brings the context under that budget, `at task brief` is allowed with no re-arm.

### Phase 4: release

- [x] Run `date`. Change CHANGELOG "Unreleased" to `## 1.21.0 — <date>`. It holds the hook-trust fix
      (dd97fbd) and phases 1–3.
- [x] Before `release.sh`, check that `EXPECT_CODEX_VERSION` equals the installed `codex --version`.
- [x] `scripts/release.sh 1.21.0`, in the background. It refuses an unclean tree: exclude the owner's
      untracked `reports/` and `research_notes/` through `.git/info/exclude` for that run only, then restore
      the file.
- [x] Push `master` and tag `v1.21.0` only after the owner's explicit yes, using
      `git -c agents.allowProtectedPush=master push origin master` and `git push origin v1.21.0`.
- [x] `at update`, then `at doctor --drift` must be silent.
- [x] Tell the owner:
  - [x] Restart the CLI.
  - [x] In Codex, open `/hooks` and trust the updated agents-core hooks. Interactive sessions need this
        once per update.

Acceptance: tag `v1.21.0` exists, `at version` reports 1.21.0, and both caches are at 1.21.0.

## Risks and unknowns

- **`CODEX_SESSION_ID` is undocumented.** A later Codex may rename it. Then `arm` exits 3 with the
  message naming both variables, which fails visibly, as today. The live check at release (phase 1) would
  catch a rename only when run, so `test-codex-live.sh` gets one line: `codex exec` → `env` contains
  `CODEX_SESSION_ID`. That line makes a model call; skip it if that test must stay call-free, and note it.
- **Subagent stops** (phase 1 live check). Unknown until probed.
- **Interactive hook trust.** In an interactive session that has not trusted the 1.20+ hooks, the guard
  is off silently. `at doctor` cannot see Codex trust state. The docs say to run `/hooks` after `at update`.
- **Codex autocompact** (300k in the owner's config) can reset context below the budget, so the
  budget may never trip. That is harmless.
- **Compaction drift (phase 3).** A compacted summary can lose detail. `state.md` stays the source of
  truth, and the orchestrator re-reads it after a compaction.
- **Per-turn cost (phase 3).** Compacting at 300k means turns cost up to ~300k input tokens before
  compaction. The owner chose 300k, trading fewer stops for a higher per-turn cost.
- **User-level window only (phase 3).** `at` reads project settings. A window set only in
  `~/.claude/settings.json` leaves the 150k budget on. Documented.

## Critique history

- 2026-12-01: drafted from live probes.
- 2026-12-01: plan-critic (sonnet) PROCEED 3.4 with six fixes, all folded into the phase briefs
  (`_runs/codex-run-guard/architecture-review.md`):
  1. Inherited env: a Codex peer started from Claude sees the parent's `CLAUDE_CODE_SESSION_ID`.
     `task_run.Harness` strips the other harness's session variables from `run_env`. Phase 1, with
     `lib/task_run.py` added to its fence.
  2. The helper `session_id()` lives in `lease.py` (stdlib only); `at.py` and `sup.py` import it lazily.
  3. Phase 2 reuses `scripts/tests/fixtures/transcripts/codex-rollout.jsonl`. It flips
     `test_sup_digest.py:220` (None → 240000) and `test-hooks.sh:~1237` (fail-open → note written), and
     adds an `"info":null` line. Rollout `input_tokens` already include cached tokens.
  4. Every test env-scrub list gets `CODEX_SESSION_ID` (`test_lease.py`, `test_sup_ask.py`,
     `test_sup_topics.py`, `test_sup_watch.py`, `test_sup_tick.py`, `test-at.sh`). Phase 1.
  5. Stale prose joins the fences: the `last_context` docstring and the `context-guard.sh` header
     (phase 2), the `at.py` message (phase 1), and the "never `Run: HANDOFF`" clause in `runtime-codex.md`
     (phase 2).
  6. Risk: `at lease clear` is now refused inside a Codex session; `AGENTS_LEASE_OWNER=1` stays the
     owner's escape.

## Execution log

- 2026-12-01, phase 1 (large mode, Codex peer implementer, base fb36fa7): `lease.session_id()`/`session_source()`;
  run-guard, lease and `sup land` use them; `arm --watch` refused in Codex; `task_run.Harness` strips the
  other harness's session env (`run_watch.SESSION_ENV` for a codex child); owner-only refusals also fire on
  `AT_TASK_ROLE`. Peer runs: 2 of 4 (implement, fix 1). Reviews: reviewer FAIL (1 I) → fix 1 → re-review PASS;
  security PASS (5 M: 4 fixed, 1 ruled). Live: Codex armed, was sent back on "done", stopped on `Run: BLOCKED`;
  a subagent's end fires SubagentStop, not Stop. See docs/_plans/_runs/codex-run-guard/phase-1/.
- 2026-12-01, phase 2 (base 69ffeb5, codex peer run 1 of 4): `last_context` reads a Codex rollout's last
  `token_count`; the hook test flips to note written and brief refused; runtime-codex.md no longer says exit 3.
  Review PASS (2 M ruled); run-all ok.
- 2026-12-01, phase 3 (base d35ed09, codex peer run 1 of 4): budget off when the repo sets `autoCompactWindow`
  and no `agents.contextBudget`; `pre` re-checks and clears `.ctx`; note offers `/compact`; docs. Review PASS
  (2 M ruled); run-all ok.
- 2026-12-01, final review (unanchored, sonnet): PASS, 2 I + 1 M fixed by the codex peer (c716d82), 1 M ruled.
- 2026-12-01, phase 4: released 1.21.0 (d7239ae, v1.21.0), pushed on the owner's word, `at update` done, drift silent. Run complete.
