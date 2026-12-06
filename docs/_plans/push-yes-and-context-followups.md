# Plan: owner yes that works, and a smaller coordinator context (1.29.0)

Status: revised 2026-12-06 after plan-critic round 1 (REVISE, all eight findings taken); the owner approved one
plan and an automated release and push of 1.29.0 at its end.

Sources:
- The first real use of the 1.28.0 git rules (release push of 1.28.0, 2026-12-06): the owner answered three
  times before the push went out.
- The context study of the session that ran the 1.27.0, 1.27.1 and 1.28.0 plans (8 manual compactions, context
  before each 107k to 213k), and three research threads on fixes: harness mechanisms, proxy models, template
  mechanisms. The reports stay outside the repo (session scratchpad: `context-study.md`,
  `research-template.md`, `research-proxy.md`). Shares are estimates from one session (characters / 4).

## Why

| # | Signal | Cause in the template |
|---|---|---|
| Y1 | The owner wrote "yes, push 1.28.0"; no grant was recorded and the push parked again | `grants.answer` accepts a yes word only when it is the whole message |
| Y2 | An unrelated owner request came between the question and the yes; the plain "yes" released nothing | any other owner prompt clears the pending entry, and nothing tells the agent to issue the push again |
| Y3 | The owner ran `at grant rule ...` as told and got a usage error | the `at` on PATH is the installed version; the hook message names a subcommand it may not have |
| C1 | Subagent replies came back whole: 103 notices, up to 19.5k characters; 32% of visible growth | the SubagentStop reply cap (12 lines once the report is saved) fires only for the 7 role cards and only when the brief names a valid `Report:` path |
| C2 | Briefs and resume messages written by the coordinator: 22% (52 briefs, up to 14k characters) | nothing limits a dispatch prompt; plain `docs/_plans` runs have no generated brief files |
| C3 | Each compaction restarted at 70k to 88k; a fresh session starts at about 55k. Three plans ran in one session | the context budget was off: `.claude/settings.json` and the seed set `autoCompactWindow` 300000, and `context_doctor.py` turns that into budget 0. The meter also runs only after a `git commit`, and there is no plan-boundary rule |
| C4 | The coordinator ran 45 repo-read Bash calls (100k characters), 14% | `coordinator-tools.sh` limits only a coordinator armed with `--coordinator`. `execute-plan` step 3 already arms it for a plain plan; whether that session was armed is unchecked (P0) |

## Decisions from the research

- No proxy model. A small model between worker and coordinator costs about the same tokens as the worker
  writing a short reply itself, removes no extra context and can distort findings. The worker writes the file
  and the short reply; a hook enforces it.
- No hook can shorten a background subagent's reply before it reaches the parent. `SubagentStop` can only
  refuse the reply and send the subagent back, so the cap is "refuse once, save the long reply, ask for the
  short one".
- After a compaction the harness re-attaches invoked skills (5k each, 25k total) and up to 5 recent files, and
  this is not configurable. A handoff to a fresh session is cheaper than a compaction.
- A Stop hook is silent when it exits 0 and prints nothing.

## Scope

In:
- P0 checks that size the rest.
- P1 a yes that names the action counts; an unrelated message does not lose the parked action.
- P2 a rule command that works before `at update`.
- P3 the reply cap covers every subagent of an armed session.
- P4 a coordinator context budget of about 110k that `autoCompactWindow` does not turn off, checked before a
  new phase starts; one plan per coordinator session.
- Release 1.29.0, pushed at the end (owner approved 2026-12-06).

Out:
- A proxy or digester model, a model-written brief, a per-plan sub-coordinator.
- Running plain plans through the scripted driver (`at task run` takes only ledger task IDs; 250 to 400
  lines, high risk) or through the Workflow tool: a separate plan after this one is measured.
- A length gate on dispatch prompts: an armed coordinator cannot write a file (`coordinator-tools.sh` refuses
  Write and Edit), so a refusal could only be answered by resending the same prompt. Pointer briefs stay a
  text rule (P3) and the probe measures them.
- A brief generator for plain plans (150 to 200 lines): only if the probe shows pointer briefs are not enough.
- Arming the fence for plain plans: `execute-plan` step 3 already does it. If P0 shows the studied session was
  armed and still ran repo reads, that is a finding for a later plan.
- Refusing a stop on context size: a refused `WAITING` stop would orphan a running worker.
- Shorter `execute-plan` and `supervise` bodies: dropped until P0 shows they matter.
- A free-text or model-judged yes. The grant stays a fixed word list read by a hook.
- Fixed harness overhead: owner actions below.

## Done when

- P0 has a table of the 103 replies by agent type and dispatch path (foreground, background, resumed), the
  source of the repeated stop text, whether the studied session was armed with `--coordinator`, and a yes or
  no on `PostToolUse` `updatedToolOutput` for the Agent tool.
- With a push parked and no other owner prompt since, each of "yes", "yes, push 1.28.0", "yes push it",
  "ok, push" releases it once. "yes but wait", "no", "yes?" and a message of two or more lines release
  nothing. Tests in `test-hooks.sh` cover each form.
- With a push parked, an unrelated owner prompt followed within 30 minutes by a yes that names the parked
  branch, tag or version ("yes, push 1.28.0", "yes push master") releases it. A yes that names no ref ("yes",
  "ok, push") after an unrelated prompt releases nothing, and the hook tells the agent, in that turn, to issue
  the push again and repeat the `Needs you:` line. A yes that names another ref releases nothing.
- A yes naming the release push (`yes, push 1.28.0`) confirms the whole parked command, every refspec (branch and tag), tested with the push line `scripts/release.sh <X.Y.Z> --push` prints: `block-dangerous-git.sh:409` skips tag refspecs today, so the tag never reaches `park`.
- A parked action that is no longer the last question does not block parking a new one.
- The `PARKED:` message gives a rule command that runs when the installed `at` is older than the hook.
- In a session with an armed run guard, a subagent of any type that ends with a reply over the cap is refused
  once: the hook saves the reply under the run directory and asks for at most 15 lines with that path. The
  `## Status:` rule still applies only to the role cards, and a session with no armed run is untouched. Tests
  cover a role card, `general-purpose`, a resumed thread, a second long reply and an unarmed session.
- For an armed coordinator on Claude Code the context budget is about 110k whatever `autoCompactWindow` says,
  and it is checked before a new phase starts, with or without a commit since the last check. Past it the new
  phase is refused with "write the handoff in `state.md`, end on `Run: HANDOFF`"; the handoff write, the
  reviews and fixes of the phase in flight, and every stop pass. Codex sessions and supervised workers keep
  today's behaviour. `execute-plan` says one plan per coordinator session.

### After release (owner)

The new hooks load only after the release, `at update` and a restart, so this does not gate 1.29.0:

- A probe run of a two-phase plain plan stays under 110k context with no compaction, no reply over 15 lines
  in the coordinator and no dispatch prompt over 2.5k characters (measured, not enforced).

## Existing solutions (searched)

- `plugins/agents-core/hooks/require-subagent-status.sh`: saves a reviewer reply to its `Report:` path and
  asks for a 12-line reply. P3 widens its matcher and adds the save for replies without a `Report:` path.
- `plugins/agents-core/hooks/context-guard.sh` and `at run-guard context`: measure context from the
  transcript after a commit, and a pre gate (`context-guard.sh` lines 50 to 63) refuses a new phase past the
  budget. `plugins/agents-core/lib/context_doctor.py` lines 22 to 24 set the budget to 0 when `autoCompactWindow` is
  set. P4 changes that rule for an armed coordinator and drops the need for a commit.
- `plugins/agents-core/hooks/coordinator-tools.sh`: limits an armed coordinator's Bash to single `at`
  commands and refuses Write and Edit; `execute-plan/SKILL.md` step 3 already arms it for a plain plan.
- `plugins/agents-core/lib/grants.py`: `YES_WORDS`, `YES_TTL`, `park`, `yes`, `answer`;
  `hooks/owner-grant.sh` is the UserPromptSubmit entry and today returns only `systemMessage`;
  `hooks/block-dangerous-git.sh` parks with the key `push|url|branch` (line 264), which carries no tag.
- `execute-plan/references/context-budget.md`: the 150k handoff rule and `Run: HANDOFF`.
- `at sup` (`context_budget`, `max_handoffs`): automatic handoff for supervised workers; P4 gives an
  interactive coordinator the same rule through the run guard.
- 1.27.0 plan `subagent-token-efficiency.md`: covered subagent cost, not coordinator context.

## Phases

Execution: parallel (waves: 1: P0, P1; 2: P2, P3; 3: P4) — P0 sizes P3 and P4; P2 edits the hook message in
the file P1 touches; P3 and P4 both edit `hooks.json` and its generated copy, so P4 follows P3.

### P0 — Checks (no product code)

Status: done 2026-12-06; see `_runs/push-yes-and-context-followups/phase-0/note.md`.

Shape: one note under `_runs/`; scripts stay in the scratch directory.

- From the studied transcript: replies by agent type, dispatch path and whether the brief had a `Report:`
  line; which got through the cap and why.
- The source of the repeated stop text (which hook, which plugin).
- Whether the studied session was armed with `--coordinator`.
- Spike: `PostToolUse` with `updatedToolOutput` on a foreground Agent call (reported to work for every tool
  now). Result: no on Claude Code 2.1.337; P3 keeps refuse-once for every call (Decision: drop the foreground path).
- If the replies came mostly through one gap, narrow P3 to that gap.

### P1 — A yes that names the action; unrelated messages keep the parked action

Architecture advisories: `_runs/push-yes-and-context-followups/architecture-followups.md` §P1.

Shape: `grants.py` at most +35 lines, `owner-grant.sh` at most +8, `block-dangerous-git.sh` at most +5; tests
in `test-hooks.sh`.

- `park` also stores the refs of the parked push (branches and tags), passed by `block-dangerous-git.sh`.
- `answer`: accept a single-line prompt of at most 80 characters that starts with a yes word and whose
  remaining words all come from a fixed set (push, merge, it, the, to, release, please, plus a branch, tag or
  version of the parked action; "1.28.0" matches the tag `v1.28.0`). Anything else is not a yes.
- A yes that names no ref releases only an action parked since the previous owner prompt (today's rule).
- A yes that names a parked ref releases an action parked up to 30 minutes ago, whatever was said in between.
  This path has its own constant; `YES_TTL` and `_live` stay as they are for the grant itself.
- An unrelated prompt no longer deletes the pending entry; it marks it "not the last question". A marked
  entry does not block a new `park` (the new one replaces it).
- When a yes matches a marked entry without naming its ref, `owner-grant.sh` returns one `additionalContext`
  line naming the parked action, so the agent issues it again and asks once.
- Security review required: the grant stays bound to session id and harness PID, one use; the fences on the
  grants module stay as they are.

### P2 — A rule command that works before `at update`

Architecture advisories: `_runs/push-yes-and-context-followups/architecture-followups.md` §P2.

Shape: at most +10 lines; one test.

- The `PARKED:` message prints the rule command with the hook's own plugin path
  (`python3 <plugin>/lib/at.py grant rule ...`). `git-discipline/SKILL.md`: one sentence on the same.

### P3 — Reply cap for every subagent of an armed session

Architecture advisories: `_runs/push-yes-and-context-followups/architecture-followups.md` §P3.

Scope per `_runs/push-yes-and-context-followups/phase-0/note.md` §2 (no-save-path gap plus wider matcher).

Shape: `require-subagent-status.sh` at most +40 lines; `hooks.json` matcher; generated files from `build.py`.

- The matcher covers every agent type, but the script does two separate things: the `## Status:` rule, for
  the role cards as today, and the length cap, for any type when the session has an armed run guard. A
  subagent of an unarmed session passes untouched.
- Over the cap (15 lines or about 1.5k characters): save the reply under the run directory, refuse once, ask
  for status, verdict and the path. A second long reply passes with a warning line, so a subagent can never
  loop.
- The cap applies to the short reply only, never to the saved report (`reviewer.md:93` keeps its 40 lines). It is defined once in `agents-core:subagent-protocol` and the cards point at it.
- `execute-plan/references/briefs.md`: every brief asks for the 15-line reply, and points at the plan, task
  or state file by path and heading instead of pasting text.

### P4 — A coordinator budget that is on, checked before a new phase

Architecture advisories: `_runs/push-yes-and-context-followups/architecture-followups.md` §P4.

Numbers and mechanics in `_runs/push-yes-and-context-followups/phase-0/note.md` §3.

Shape: `context_doctor.py`, run-guard and `context-guard.sh` at most +40 lines; `context-budget.md` and
`execute-plan/SKILL.md` at most +6 lines.

- For an armed coordinator on Claude Code the budget is about 110k even when `autoCompactWindow` is set. Codex
  sessions and supervised workers (`at sup`, `context_budget`) keep the current rule, so no downstream repo or
  seed setting changes; the changelog says the coordinator budget is now on by default.
- The existing pre gate runs without a prior commit and refuses only the start of a new phase (`at task phase
  start`, or for a plain plan an implementer dispatch while no row is `implementing` or `fixing`). Handoff
  writes, reviews, fixes and stops are never refused.
- Text: one plan per coordinator session; after closeout end on `Run: HANDOFF` naming the next plan. One line
  of reason: a compaction restarts at 70k to 88k, a fresh session at about 55k.

## Owner actions (no code)

1. `at update` and a CLI restart after each release.
2. Turn off plugins and connectors not used in this repo (`enabledPlugins`, `skillOverrides: "off"`): their
   tool and skill listings are about 25k of the 55k tokens a session starts with. Check with `/context`.
3. Shorten the caveman per-prompt hook text in that plugin (585 characters on every prompt).

## Risks and unknowns

- P1 widens what counts as a yes. A fixed word set keeps it a pattern match; the 30-minute window applies
  only to a yes that names a parked ref.
- P3: a 15-line reply can hide a finding. The full reply is saved before the refusal, and the path is in the
  short reply.
- P3: a refused reply costs the subagent one more turn. P0 says how often that would have happened.
- P4: a forced handoff loses what is only in chat. `state.md` must carry every open decision first.
- P4 refuses a new phase; a wrong threshold blocks real work. The budget stays a config value.
- P4 turns on a budget that was silently off: a run in a repo with a 300k compaction window now hands off at
  about 110k instead of compacting.
- Whether the studied session was armed with `--coordinator` is unchecked; P0 answers it.
- All shares come from one session; thinking size was inferred.

## Critique history

- 2026-12-06 plan-critic: REVISE (composite 2.6; report
  `_runs/push-yes-and-context-followups/plan-critique-1.md`). Findings: a yes naming only the kind could
  release an old push; P1 missed its side effects (own TTL, the park refusal, `additionalContext`, refs in
  `park`); the dispatch length gate asked an armed coordinator to write a file it cannot write; P4's stop and
  dispatch refusals would block the handoff and orphan workers; the budget was off through
  `autoCompactWindow`; P3's wider matcher would send the Status refusal to every subagent; arming plain plans
  already exists; P3 and P4 conflicted in one wave. Resolution: all eight taken. The long window needs a named
  ref; the length gate and the arming phase are dropped; P4 gates only a new phase and turns the budget on for
  an armed coordinator; P3 splits the cap from the Status rule and applies only to armed sessions; P4 moved to
  wave 3.

## Execution log

- P0 done 2026-12-06 (base 20a58a4, review PASS 0 blocking). Decisions: P3 scope = no-save-path gap + wider matcher, absolute `Report:` paths a followup; drop the P3 foreground `updatedToolOutput` path (spike negative); P4 includes removing the `.ctx` precondition, widening the prefilter and a `PreToolUse` `Agent` matcher.
- P1 done 2026-12-06 (base c7972c3). A yes that names a parked branch or tag releases the push for 30 minutes; an unrelated prompt marks the entry stale instead of deleting it; the release push line carries its tags. Review PASS, security PASS (re-review after fix 2), 0 blocking; advisories in `_runs/push-yes-and-context-followups/phase-1/followups.md`. Total: code net +42, tests net +82.
- P3 done 2026-12-06 (base f52b599, implemented at c7972c3). Every subagent of an armed session gets a 15-line reply cap; the matcher is `*`. Review FAIL on size, fixed in round 1, re-review PASS, 0 blocking; advisories in `_runs/push-yes-and-context-followups/phase-3/followups.md`. Total: code +53 -13, tests +40 -7, docs +8 -3, generated +3 -3.
- P2 done 2026-12-06 (base 5c65b3e). The `PARKED:` push message now prints a rule command with the hook's own plugin path, so it runs before `at update`; one test; one sentence in `git-discipline`. Review PASS, 0 blocking; followups in `_runs/push-yes-and-context-followups/phase-2/followups.md`. Total: code net +2, tests net +1.
- P4 done 2026-12-06 (base 24e14bc, implemented at 5c65b3e). An armed coordinator gets the 110k budget despite autoCompactWindow, and the guard also runs before an `Agent` dispatch. Review FAIL on the HANDOFF docs, fixed in round 1, re-review PASS (re-review-1.md not on disk at commit time), 0 blocking; advisories in `_runs/push-yes-and-context-followups/phase-4/followups.md`. Total: code net +18, docs net +3, tests net +27, generated +9.
- Final review and repair 2026-12-06 (range 20a58a4..481eaf5, repair 1d70afa). Peer unavailable (exit 3); anchored native review final-review-1 found one important item (armed Codex coordinator got 110k), repaired in 1d70afa so Codex keeps the pre-P4 rule, re-review PASS; unanchored review final-review-2 had 4 minor items. Open items: `_runs/push-yes-and-context-followups/final/followups.md`. The Done-when bullets carry no checkboxes, so none were ticked.
