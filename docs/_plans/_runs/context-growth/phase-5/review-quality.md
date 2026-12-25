## Status: DONE
## Verdict: PASS
## Findings: 4 (C:0 I:1 M:3)
1. [I] (adjacent) plugins/agents-core/hooks/require-subagent-status.sh:176-188 — A long first reply with no status line (role card or empty type, armed or dispatch-first) is refused without being saved. If the second reply is only the status block, the long text never reaches a file or the parent. If it is the full text plus a status, it is saved and passes long, so no short form is ever requested. This contradicts checklist item 2 and "a reply is never lost". Fix: call `save_reply` on this path when `over_cap` is true, name the path in the refusal, and add that case.
2. [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:82-84 — A write failure (disk full, file-size limit) is treated like a name collision. The loop can leave up to 99 empty or partial `<id>-<n>.md` files before the reply passes. Dispatch-first can now reach this, including inside the checkout.
3. [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:163-171 — A role reply with a `Report:` line, over 15 lines but at most 1,200 characters, has its report saved and then gets the cap refusal. The refusal names the `replies/` copy as `Saved:`, so the parent gets that path instead of the report path. Dispatch-first can now reach this too.
4. [M] (diff) plugins/agents-core/skills/subagent-protocol/SKILL.md:70-74 — Read alone, "saves a longer reply whole and sends the subagent back once" is false for a failed save and for an input with no agent id. The failed-save rule is only in `references/dispatch-details.md`, which also repeats that the second stop passes.

## Evidence
- Session modes: armed uses the run's `replies/` (:61-62). Dispatch-first uses `.local/threads/` or the guard directory (:63-73). With both, armed wins. With neither, `reply_dir` fails, so `cap_check` and `cap_pass` stay silent.
- Agent kinds: role cards and the empty type reach `cap_check` through the status branch (:171). Unlisted types reach it at :130 with no status request. All three second-stop paths call `cap_pass` (:98, :117, :177).
- Save failure: `mkdir`, write and marker failures all return 0 without exit 2 (:118-119). No refusal happens without a confirmed save.
- `dispatch-mode.sh`: the environment exits, the session-id shape and the session-file/git precedence match the removed code. A missing or broken helper exits 0. In the status hook, `command -v dispatch_mode_on` leaves the armed-only cap.
- Duplication: both hooks decide dispatch mode only through the helper. I found no new duplicated logic that needs a finding.
- Tests: the positive cases depend on the feature. The negative cases (off, neither, environment, short reply, no id, failed save) pass without it by design, and `d3` is the positive control for the failed-save setup. No case covers finding 1, a failed marker write, or an armed DONE run in the new block.
- Size: code net +59 against an estimate of about 50, and tests +101 against about 80. The new helper and the listed cases explain both. No file is flagged.
- Not run: no tests; the pass counts are the implementer's claim. A real harness `SubagentStop` in dispatch-first mode was not exercised.
- Consequences 1: `cap_check` callers (:130, :171) and `mode_on` callers in `dispatch-mode.sh` (:63, :86, :92) keep their contracts.
- Consequences 2: `dispatch_mode_on` falls through to the local git config for any session file that is neither `on` nor `off`, as before.
- Consequences 3: the new writes go to git-ignored `.local/threads/` or to guard `replies/`, which nothing prunes (marked `simplicity:`).
- Consequences 4: the first-stop status refusal is the remaining unsaved path (finding 1).
- Consequences 5: a failed save persists nothing intended, apart from the leftovers in finding 2. The warnings carry only paths, not reply text.
- Consequences 6: removing dispatch support fails the `d1`, `d3`, `g1` and `g2` cases. Removing `cap_pass` fails the second-stop cases. Removing the id filter fails the `../up` case.

Report: docs/_plans/_runs/context-growth/phase-5/review-quality.md