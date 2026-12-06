# Research: automatic compaction for the coordinator (2026-12-06)

Question: the owner runs /compact by hand near 35% context. Can compaction run on its own, decided by the
harness, the agent or the orchestrator? Read-only study; nothing edited or committed.

Labels: DOCUMENTED (official docs or changelog, URLs at the end), OBSERVED (this repo), UNVERIFIED (not confirmed).

## 1. Autocompact trigger and threshold

- DOCUMENTED: with no window set, compaction runs at the model's context limit, except: Sonnet 4.6 and Opus 4.6
  without extended context at 200K; current 1M models (Fable, Sonnet 5+, Haiku 5.5, Opus 4.7+) near 400K (`auto`).
  (model-config.md, "Default auto-compact thresholds")
- DOCUMENTED key: `autoCompactWindow` in a settings file, token count >= 100000 or `"auto"`. Per-model
  `modelSettings.<model>.autoCompactWindow` wins over the top-level key in the same file (v2.1.288+).
  (settings-reference.md, model-config.md "Set the auto-compact window")
- DOCUMENTED env: `CLAUDE_CODE_AUTO_COMPACT_WINDOW` = tokens, minimum 100000. No suffix means tokens, so `200`
  is 200 tokens. `k`/`M` suffixes need v2.1.304+. It overrides the flag, the command and the settings key.
  (env-vars.md)
- DOCUMENTED env: `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` = 1-100, percent of the auto-compact window at which
  compaction triggers; lower compacts earlier. Applies only to sessions that compact before the model's context
  limit. (env-vars.md). No settings.json key for it was named in the fetched text.
- DOCUMENTED flag and command: `claude --autocompact 200k` (one launch, overrides settings scopes);
  `/autocompact 200k` saves per model; `/autocompact auto` resets. (model-config.md)
- DOCUMENTED: statusline and `/context` percentages count against the auto-compact window (changelog 2.1.336).
  So `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=35` matches the number the owner sees. Example: window 300000 triggers at 105000.
- DOCUMENTED risk: a window too small for CLAUDE.md plus skills refills right after each pass; changelog
  2.1.335/2.1.336 added an "Autocompact is thrashing" error and a give-up notice.

## 2. Can a model or a hook trigger compaction?

- DOCUMENTED: no. No hook output field, tool or hook-issued slash command is documented to start compaction.
  PreCompact can only block or supply summary instructions. (hooks.md, PreCompact)
- DOCUMENTED: no model-callable tool runs /compact. A model can only write "run /compact" for the owner.
- UNVERIFIED: whether `/compact` works in headless `claude -p`. headless.md does not list it; do not rely on it.
- Plain answer: a model or hook cannot trigger compaction. Only the thresholds above make it automatic.

## 3. PreCompact, PostCompact, SessionStart compact, CLAUDE.md

- DOCUMENTED PreCompact: matcher `manual` (/compact) or `auto` (auto-compact, idle compaction). Input adds
  `trigger` and `custom_instructions` (manual only; null otherwise). Exit 2 or `"decision": "block"` blocks.
  A blocked proactive compaction is skipped; a blocked recovery from a context-limit error fails the request.
  Stdout on exit 0 becomes the summary instructions, capped at 10,000 characters. (hooks.md, PreCompact)
- DOCUMENTED PostCompact: same matchers. Input adds `trigger` and `compact_summary`. No decision control.
- DOCUMENTED SessionStart matcher `compact`: fires after compaction; `source` is `"compact"`; `additionalContext`
  and stdout join the compacted context. (hooks.md, SessionStart; context-window.md)
- DOCUMENTED survivors: project CLAUDE.md and unscoped rules (re-read from disk), auto memory, plan-mode plan,
  invoked skills (5k each, 25k total), up to 5 recent files, background commands and subagents keep running.
  Conversation-only instructions are summarized away. (context-window.md, "What survives compaction")
- DOCUMENTED: no CLAUDE.md "Compact Instructions" section. memory.md says project CLAUDE.md reloads after /compact.

## 4. Reading context usage

- DOCUMENTED statusline JSON: `context_window.used_percentage`, `remaining_percentage`, `context_window_size`,
  `total_input_tokens`, `total_output_tokens`, `current_usage` (null after /compact until the next call),
  `exceeds_200k_tokens`, `transcript_path`. (statusline.md, "Context window fields")
- DOCUMENTED hook input: `session_id`, `transcript_path`, `cwd`, `permission_mode`, `effort`, `hook_event_name`.
  No usage field; the transcript may lag. (hooks.md, common input; hooks-guide.md)
- So `used_percentage` reaches only the statusline script; hooks must sum the transcript themselves.
- UNVERIFIED: how often the statusline script runs (the hook input carries no usage field).
- OBSERVED: `hooks/context-guard.sh` already reads `.transcript_path` and calls `at run-guard context` (lines 41-47).

## 5. What the repo already has (not proposed below)

- OBSERVED `hooks/hooks.json`: PreToolUse and PostToolUse `context-guard.sh`; SessionStart matcher `resume|compact`
  runs `run-guard-remind.sh` (re-tells an armed session its open targets); `dispatch-mode.sh session` on every
  source. No PreCompact, PostCompact or statusline hook.
- OBSERVED `context-budget.md`: with `autoCompactWindow` set, no budget stop unless `agents.contextBudget` is set.
  After compaction the coordinator re-reads `state.md`.
- OBSERVED `lib/context_doctor.py` lines 22-24: a positive `autoCompactWindow` sets the budget to 0. Lines 11-13
  also read `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, `DISABLE_AUTO_COMPACT` and
  `CLAUDE_CODE_MAX_CONTEXT_TOKENS` from `env`. Only the settings-file key feeds the budget switch (`guard_budget`); the env keys are reported.
- OBSERVED `lib/at.py` lines 398 and 445: setup writes `autoCompactWindow` into `.claude/settings.json` if absent.
- Codex (OBSERVED in code only: `context_doctor.py` line 111 reads `model_auto_compact_token_limit`; UNVERIFIED, Codex docs not fetched).
- OBSERVED `docs/_plans/push-yes-and-context-followups.md` P4 (in progress, 1.29.0): a coordinator budget of about
  110k, checked before each new phase, that `autoCompactWindow` does not switch off; it hands off with
  `Run: HANDOFF` and does not compact. C3 found compactions restart at 70k to 88k, a fresh session at about 55k.

## 6. Options, ranked by effort

A. Config only (recommended). Owner sets the trigger.
- Configure: in `.claude/settings.json` under `env`, `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` = 35 (percent of the window
  the statusline shows), or `CLAUDE_CODE_AUTO_COMPACT_WINDOW` = a token count. Compaction then runs with no step.
- Code: 0 lines. Optional: 5 lines in `context-budget.md` naming the value, plus about 15 lines of tests.
- Can go wrong: (a) mid-phase compaction keeps only summarized text; worker IDs and decisions that live only in
  conversation are at risk. Background workers keep running and the compact hook re-states open targets, but IDs
  not in `state.md` are not covered. (b) Too low a value thrashes. (c) Each compaction rewrites the cached prefix,
  so the next call pays a cache miss. (d) A positive `autoCompactWindow` turns the repo budget off until P4 ships.

B. Config plus a PreCompact hook (state kept before the summary).
- Configure: Option A plus a `PreCompact` entry in `hooks.json`, matcher `auto|manual`.
- Code: about 35 lines of bash in a new `hooks/precompact-state.sh` (find the armed run from `.session_id`, print
  a fixed instruction: keep open worker IDs, the `state.md` path and pending decisions; under 10,000 characters),
  plus about 30 lines of tests in `hooks/tests/test-hooks.sh`. Total about 70 lines.
- No block: a blocked auto compaction near the limit fails the request.
- Can go wrong: the hook runs on the compaction path, so a bug stalls compaction. `custom_instructions` is null on
  auto, so the hook must read state from disk. stdout is capped. PreCompact is documented for Claude Code only;
  any Codex equivalent is UNVERIFIED. Cache cost as in A, plus one summary turn.

C. Move the trigger from compaction to handoff (changes the goal).
- Configure: nothing new; leave `autoCompactWindow` unset so compaction stays the fallback.
- Code: change the threshold in `context_doctor.py` and `context-guard.sh` (about 10 to 20 lines) once P4 lands.
- Can go wrong: the owner gets a fresh session at 35% instead of a compaction. The handoff must carry every worker
  ID and decision (run-state.md covers this). A fresh start costs about 55k per C3.

## 7. Recommendation

Option A. It is native, needs no code, and gives the no-manual-step behaviour asked for. Measure one long run first:
note the statusline percentage at the trigger and whether any worker ID or decision was lost. Add Option B only if
the measured run loses one. Choose Option C only if the owner wants a fresh session rather than a compaction.
## Sources

- https://code.claude.com/docs/en/model-config.md
- https://code.claude.com/docs/en/context-window.md
- https://code.claude.com/docs/en/env-vars.md
- https://code.claude.com/docs/en/hooks.md and https://code.claude.com/docs/en/hooks-guide.md
- https://code.claude.com/docs/en/statusline.md
- https://code.claude.com/docs/en/headless.md
- https://code.claude.com/docs/en/memory.md
- https://code.claude.com/docs/en/settings-reference.md
- https://code.claude.com/docs/en/changelog.md
