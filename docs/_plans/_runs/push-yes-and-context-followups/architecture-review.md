## Status: DONE_WITH_CONCERNS
Report: docs/_plans/_runs/push-yes-and-context-followups/architecture-review.md

## Architecture verdict: REVISE
## Verdict: REVISE (composite 2.8; Uncertainty at 1)
## Blocking findings: 3
1. P1: the tag never reaches `park` on the release push, so "yes, push 1.28.0" (the Y1 case) still releases nothing.
2. P3: cutting the reviewer card from 40 lines to 15 shrinks the saved report itself. Review evidence is lost and no owner `Ruling:` covers it.
3. Done when: the probe item cannot be measured in this run. New hooks load only after the release, `at update` and a restart.
## Required plan changes: (1) P1 collects every refspec before `require_confirmed` and tests through the hook with the `release.sh` push line. (2) P3 keeps the report length and caps only the second, short reply. (3) Move the probe to after the release, so it does not gate 1.29.0.
## P1 (in flight): redirect it, do not stop it. Add blocking 1 to the brief now. Also send A1 to A3 below: exact ref match, the merge caller, and what "no" does.

### Scores
| Axis | Score | Delta | Evidence |
|---|---|---|---|
| Assumption audit | 2 | — | Wrong path for `context_doctor.py`. "The existing pre gate" never fires on `at task phase start`. Tags never reach `park`. The probe assumes new hooks are live in this run. |
| Scope creep | 4 | — | Each phase maps to a signal (Y1–Y3, C1–C4). The Out list is explicit and correct (no proxy, no length gate, no driver for plain plans). |
| Existing solutions | 4 | — | Most codebase cites check out (`require-subagent-status.sh`, `context-guard.sh:50-63`, `grants.py`, `block-dangerous-git.sh:264`). The harness research is real: `updatedToolOutput` works for all tools since 2.1.121, with a caveat that the output must keep the tool's native shape (sources below). |
| Minimalism | 3 | — | Each phase states a size cap. The P4 trigger for plain plans adds an Agent matcher and parses `state.md` rows in bash. P3 restates the report contract in 7 cards and `briefs.md` instead of its single source. |
| Uncertainty | 1 | — | The plan names one known risk ("a 15-line reply can hide a finding") and one mitigation ("full reply saved"). P3's own card change defeats that mitigation. The probe gate cannot be reached in this run. Codex behaviour of P3 and P4 is unspecified. |
| **Composite** | **2.8** | — | Round-1 report `plan-critique-1.md` is absent, so there is no delta. |

### Blocking findings
**B1 — §P1, bullet "`park` also stores the refs …"; Done when, line 69.**
- `block-dangerous-git.sh:409` skips every `refs/tags/*` refspec.
- The release line `git push --atomic origin refs/heads/master:refs/heads/master refs/tags/v1.28.0:refs/tags/v1.28.0` (`release.sh:52`) puts the branch first.
- So `require_confirmed master` (`:411`) runs `park` and exits 2 at `:294-298`. The loop never reaches the tag.
- `park` gets only `push|url|master`. "1.28.0" is not a parked ref, the fixed word set rejects "yes, push 1.28.0", and Y1 stays broken.
- Tests that call `grants.py` with hand-made refs would pass anyway.
- Fix:
  - Collect the refs of all positionals into one variable before the refspec loop at `:397`, and pass them to `park`.
  - Add one `test-hooks.sh` case that runs the exact `push_line` through `block-dangerous-git.sh` and then sends "yes, push 1.28.0" to `owner-grant.sh`.

**B2 — §P3, Shape: "reviewer card from 40 lines of reply to 15".**
- `reviewer.md:93` says "your reply **is** the report … stay under 40 lines". The hook saves that first reply byte for byte (`require-subagent-status.sh:77`).
- A 15-line cap on the card caps every saved review report. That loses review evidence on the changed path.
- It also breaks the risk mitigation at plan line 190. No owner `Ruling:` covers it.
- Fix:
  - Leave the length of the report reply unchanged.
  - Apply the 15-line cap only to the reply after the refusal.
  - Change the short-form length once, in `subagent-protocol/SKILL.md:62-67`, which `briefs.md:7-8` names as the only definition. Today it says 12 lines; the plan says 15.

**B3 — Done when, line 87 (the probe).**
- Hooks run from the installed plugin. The plan's own Owner actions, line 181, say `at update` and a restart come after each release.
- So no run before the 1.29.0 release can measure the new P3 and P4 behaviour. The final review will find an acceptance criterion that cannot be met.
- Fix: move the probe line to a "After release (owner)" item, or a follow-up plan, and say it does not gate 1.29.0.

### Advisory findings
- **A1 §P1, ref matching.** Say the ref match is exact, token for token. The only normalisation is a leading `v`. Tokenise so `/` and `.` inside ref names stay intact, and strip only trailing `,.!`. Add tests that "yes push 1.2" and "yes push maste" release nothing. Today's word handling is at `grants.py:349`.
- **A2 §P1, merge caller.** `pr_merge.py:343` calls `grants.park(session(), url)` and is not in P1's Shape. Say merge passes no refs and gets only the short path. Word the `additionalContext` line so it fits a merge too ("issue it again"). Add one test with a marked merge entry.
- **A3 §P1, marked entries.** Today any owner prompt deletes the pending entry (`grants.py:347-348`). Under P1, a "no" only marks it, and a named-ref yes can still release it for 30 minutes. Delete the entry when the prompt starts with no, don't, stop or wait. Also delete expired entries: otherwise the fast path at `owner-grant.sh:27` sends every prompt to python.
- **A4 §P1, grants fences.** If P1 adds a CLI subcommand to `grants.py`, add it to the fence regex at `block-dangerous-git.sh:509`. "Stay as they are" is wrong in that case.
- **A5 §P4, trigger.** The pre gate fires only on `*task*brief*` and `*brief.md*` (`context-guard.sh:22,54`). It never fires on `at task phase start` (`execute-plan/SKILL.md:182`), and it needs `.ctx` first (`:51`). Make that trigger widening explicit and extend the tests at `test-hooks.sh:1987-2031`.
- **A6 §P4, condition for plain plans.** "No row is `implementing` or `fixing`" refuses a fix dispatch made while the row is still `reviewing`. `run-state.md:93` lists the statuses. Add `reviewing` to the in-flight set.
- **A7 §P4, missing details.** Shape omits `hooks.json` and `at.py`, yet the Execution line says P4 edits `hooks.json`, and the budget is read at `at.py:1692-1693`. Also name:
  - how Claude Code is told apart from Codex (transcript format or path);
  - that an explicit `git config agents.contextBudget` still wins over the 110k default.
- **A8 Existing solutions, path.** It says `scripts/study/context_doctor.py`. The real file is `plugins/agents-core/lib/context_doctor.py:22-24`.
- **A9 §P3, Codex.** The `build.py:77-78` comment says Codex workers may share the parent session id and have no `agent_id` actor contract. The short-reply marker needs `agent_id` (`require-subagent-status.sh:25-36`). Say that Codex keeps today's behaviour. Also say an unarmed session keeps today's save-and-shorten for role cards: line 88 has no arming check, and "untouched" can be read as removing it.
- **A10 §P3, saved replies.** Name the save path and file name for a reply with no `Report:` (for example `<run dir>/replies/<agent_id>-<n>.md`). Say which run wins when the marker names more than one. Note that the files land in the tracked `_runs/` tree.
- **A11 Waves and release.** P2 and P3 both append to `test-hooks.sh` in wave 2: expect a merge conflict in parallel lanes. The release step has no owner for the hand-dated CHANGELOG 1.29.0 heading, which the worker setup also flagged.
- **A12 §P0, spike.** Test `updatedToolOutput` with the Agent tool's native output shape. A string replacement can be ignored silently.

### Freshness and applicability
- Checked against base 20a58a4: every cited hook and lib file exists with the behaviour described, except A5 and A8.
- Phase boundaries can be committed independently. P1 owns the `park` signature together with its hook caller; P2 follows it; P4 follows P3 on `hooks.json`.
- Every claim about existing code is backed by implemented code. The only claim about planned behaviour is the P0 spike.

Sources:
- [PostToolUse docs issue: all-tool `updatedToolOutput`](https://claudeissues.com/issue/54161-docs-posttooluse-docs-still-describe-mcp-only-updatedmcptooloutput-instead-of-al)
- [`updatedToolOutput` ignored when shape mismatches](https://claudeissues.com/issue/86753-posttooluse-hookspecificoutput-updatedtooloutput-silently-ignored-when-shape-doe)