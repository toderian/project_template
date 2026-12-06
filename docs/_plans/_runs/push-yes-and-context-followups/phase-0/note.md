# P0 note: checks (no product code)

Studied session: `dff046c9-d01f-4781-8111-8a88b6a26a3c.jsonl` (transcript lines 1-3763, the span the context study used). Method and raw output in `report.md`.

## 1. Findings per check

1. Replies by agent type and dispatch path. 103 notices (51 distinct task ids; 52 notices are resumed threads), 291,727 characters, max 18,791. 76 notices (74%) are over the cap (15 lines or 1,500 characters) and carry 271,855 characters (93%). Dispatch path: 50 of 56 Agent calls delivered by notice (background style); 6 calls came back as a foreground tool result (not in the 103). Resumed threads: 52 notices; 38 of them over the cap (execution-worker 29 of 40, implementer 7 of 9, plan-critic 2 of 2). Table by type is in `report.md`.
   Why replies got through, by gap (over-cap notices only; hook = `require-subagent-status.sh`):
   | Gap | Over cap | Chars |
   |---|---|---|
   | Role card, brief has no `Report:` line (no save path) | 53 | 177,155 |
   | Role card, brief has a relative `Report:` path, still long | 11 | 47,745 |
   | Type not in the SubagentStop matcher (`general-purpose` 5, `claude-code-guide` 2) | 7 | 27,020 |
   | Role card, brief has an absolute `Report:` path (hook accepts only `docs/...` relative) | 5 | 19,935 |
   The 11 relative-path cases are mostly resumed execution-worker threads and reviewers whose reply ends with the path but is long anyway (the 12-line ask came after a save only when the reply passes the Status check and exceeds 1,200 characters); not separated further.
2. Source of the repeated stop text: `{}` stdout of the `Stop` hook `agents-core/hooks/run-guard.sh` (hooks.json lines 41-44), 140 `hook_success` attachments, 712 bytes of JSON each in the transcript. It is the empty answer of the run guard, not a SubagentStop message. The SubagentStop script (`require-subagent-status.sh`) printed nothing visible in the transcript.
3. Armed with `--coordinator`: yes. `at run-guard arm --coordinator` ran at transcript lines 840 (subagent-token-efficiency), 1988 (thread-management-followups), 2649 (push-policy); the marker `~/.local/state/agents-template/run-guard/dff046c9-...` has `meta coordinator on`. Only 10 of the 103 notices precede the first arm. So the 45 repo-read Bash calls (C4) happened in an armed session: per the plan this is a finding for a later plan, not P3/P4.
4. Spike `PostToolUse` `updatedToolOutput` on the Agent tool: NO on Claude Code 2.1.337. Tested with `claude -p --model haiku --settings`, a PostToolUse hook matching `Agent` and returning `updatedToolOutput` as a string and as an object: the model got the original `PINEAPPLE` result both times (foreground, `run_in_background false`). Without the flag the Agent call launched in the background and the hook saw only the `async_launched` ack. So refuse-once stays the only mechanism, for foreground and background.
5. One gap? Yes, mostly (see section 2).

## 2. P3 scope

P3: narrowed to the no-save-path gap. The cap exists today but only saves when the brief names a valid relative `Report:` path under `docs/_plans/_runs` or `docs/tasks_manager/_runs`; 53 of 76 over-cap replies (66% of the over-cap characters) came from role cards whose brief had no `Report:` line, and 60 of 76 (75%, 204k of 272k characters) with the 7 notices of the 2 unmatched types. Build P3 as: (a) in `require-subagent-status.sh`, when the session has an armed run guard and the reply is over the cap with no usable `Report:` path, save the reply under the armed run directory (`<run dir>/replies/<agent-id>.md`, create the dir) and refuse once asking for at most 15 lines ending `Saved: <path>`; the marker keyed by agent id keeps it from looping; (b) widen the matcher to every agent type, with the `## Status:` rule still only for the seven role cards; (c) count a resumed thread's second stop as a new reply (29+ of the over-cap notices are resumed execution-workers), so the marker must be removed after it passes, as today. Absolute `Report:` paths (5 cases) are out of the plan: see `followups.md`. The brief rule in `briefs.md` (15-line reply, pointer not pasted text) and the 40-to-15 card clause stay, since 53 briefs asked for no `Report:` line at all. There is no `updatedToolOutput` path, so no foreground special case.

## 3. P4 numbers

- Budget today: `CONTEXT_BUDGET = 150000` in `plugins/agents-core/lib/context_doctor.py:9`; `guard_budget` (lines 16-25, `return 0` at line 24) returns 0 whenever a repo `autoCompactWindow` is positive. The plan cites `scripts/study/context_doctor.py` lines 22-24: wrong path, the file is `plugins/agents-core/lib/context_doctor.py`, lines 22-23 hold the `return 0` rule. This repo: `.claude/settings.json` and the seed set `autoCompactWindow` 300000; `git config agents.contextBudget` unset. So budget is 0 here today.
- Where it is checked: `hooks/context-guard.sh post` (after `git commit`) writes `<marker>.ctx`; `pre` runs only when `.ctx` exists (`context-guard.sh:51`) and only for `at task brief` or a `*/_runs/*/phase-*/brief.md` write (lines 21-23 prefilter, 52-55). The measure is `at run-guard context` (`lib/at.py` `_run_guard_context`, ~line 1683), which reads the last transcript turn via `sup_digest.last_context`. hooks.json registers `pre` only for matchers `Bash` and `Write|Edit|MultiEdit|apply_patch`: there is no `Agent` matcher, so a plain-plan implementer dispatch is not seen by any gate today. P4's "implementer dispatch" gate therefore needs a new `PreToolUse` `Agent` matcher in hooks.json (and the Codex copy), and `at task phase start` needs to be added to the prefilter and the grep at line 54. Both are inside the plan's +40 line estimate only if kept to those two additions.
- Measured context, studied session: first request 55.3k; start of each segment after compaction 69.7k to 88.3k; before each of 8 compactions 149.2k, 106.7k, 115.7k, 122.7k, 127.0k, 133.2k, 161.2k, 213.2k (7 of 8 above 110k). Growth per segment 35k to 125k (495k real over 8 segments, 62k average). Budget 110k leaves 55k of growth from a fresh start (55k) and 22-40k after a compaction (70-88k); so roughly one phase per 60k.
- Probe target (plan): two-phase plain plan under 110k, no reply over 15 lines in the coordinator, no dispatch prompt over 2.5k characters. Measured baseline: 52 Agent briefs 151k chars (avg 2.9k, max 14.5k); 31 SendMessage 77k chars (avg 2.5k). The 2.5k brief limit is at about the current average, so most briefs must shrink.

## 4. Drop candidates and corrections

- `Decision: drop` the "foreground special case" wording in P0/P3 ("If it works, P3 uses it for foreground calls"): spike says no. Plan text can stay as history but P3 must not depend on it.
- Correct the P4 path `scripts/study/context_doctor.py` to `plugins/agents-core/lib/context_doctor.py` (rule at line 24, not 22-24).
- The plan says the pre gate is at `context-guard.sh` lines 50-63, which is right, and it fires only after a post-commit `.ctx`, only on `at task brief` or brief.md writes; P4 must change the `.ctx` precondition and the prefilter, and add an `Agent` matcher; this is more than "drop the need for a commit".
- C4 (armed session still ran 45 repo reads): the Out line "if P0 shows the studied session was armed ... later plan" applies; nothing for this plan.
- The Critique history cites `_runs/push-yes-and-context-followups/plan-critique-1.md`, which does not exist in the run dir (worker-setup noted it too). Not blocking.
- Candidate: P3 clause "reviewer card from 40 lines of reply to 15" is cheap but not evidence-backed: the 6 reviewer replies over the cap came from briefs with `Report:`; the cap, not the card, is what fires. Keep, low value.

## Known limits
- The share of the P3 gap counts 10 notices from before the session was armed.
- The 11 relative-path-but-long cases are not split into failed saves versus replies the hook never asked about.
- The spike used a string and a partial object; the architecture review (A12) says `updatedToolOutput` may be ignored on a shape mismatch, so "no" is not final.
