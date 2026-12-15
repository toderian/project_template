# Plan: measure, then give a 1-hour cache only to threads that are resumed

Status: executing since 2026-12-08. P1 PASS, P2 committed (c1cafe9). P3 waits on the owner re-pin of RedMesh.

Source: the transcript study of 2026-12-08 (9 downstream repos, 2026-11-03 to 2026-12-08, 1,494 Claude
subagents) plus a docs check of Claude Code's cache and resume rules. The per-repo numbers name downstream
projects, so they stay in the session scratchpad. Units: input x1, cache write x1.25 (5 min) or x2.0 (1 h),
cache read x0.1, output x5. The 1 h write rate is from Anthropic pricing; P1 reads it back.

## Why

| # | Signal | Cause |
|---|---|---|
| C1 | The main thread is 25-73% of each repo's spend; in the two largest repos the median turn re-reads 157-190k of context, and 40-50% of turns pass 200k | every turn re-reads the whole context; tool output (file reads, shell logs) stays in it |
| C2 | A subagent resumed after a 5-60 min idle gap re-wrote its whole context in 81 of 96 cases; the main thread did so in 6 of 1,754 | Claude Code gives the main conversation a 1 h cache and subagents 5 min (docs: prompt-caching, "Which TTL each request gets") |
| C3 | No agent type would have gained from a 1 h cache (gap share 0.00-0.32 against a break-even of 0.39) | measured with `dispatch-first` off everywhere, so threads were rarely resumed |
| C4 | Five repos pin agents-core per project at 1.2.0-1.25.0, so 1.27.0's fixes never reached them | owner action 1 of `subagent-token-efficiency.md` not done |

`dispatch-first` already moves work out of the main context (C1) and already sends follow-ups to the same
thread by name (`dispatch-first/SKILL.md` §"Managing threads"). Those resumes pay a full re-write after 5
idle minutes (C2). C3 cannot say whether a 1 h cache pays under `dispatch-first`, because the mode was off.
So: turn the mode on where it is cheapest to learn, measure per role, then set a 1 h cache on the cards
that qualify. A new card only if no existing card can hold the work.

## The metric

Per agent type, over its turns:

- `N`: cache writes not on a gap turn.
- `X`: context on gap turns (first turn after a 5-60 min idle gap), counted as cache reads plus cache
  writes on that turn. The same number on a 5 min card, a 1 h card, and a 1 h card that missed its cache
  (usage credits, eviction), so it does not change when a card moves.

Cost on 5 min: `1.25 (N + X)`. On 1 h: `2.0 N + 0.1 X`. The 1 h cache wins when `X / N > 0.65`.
(Equivalent to the round-1 form `R / W > 0.39`, where `W = N + R`.) Gaps over an hour cost a full write on
either card and count in `N`.

## Decision rule: which cards get the 1 h cache

1. Every card keeps the 5 min default until measured.
2. A card moves to 1 h when `X / N >= 0.75` over at least 20 runs in 30 days, and back to 5 min below 0.5.
   The gap between the two keeps it from flipping. `X / N` is computed the same way on both cards.
3. Reviewers and other independent judges stay fresh per `dispatch-first` §"Managing threads", so they are
   not resumed and never qualify.
4. A thread idle over an hour has lost its cache on either setting; the existing fresh-thread rules apply.

## Scope

In:

- P1 probe: a plugin-loaded card with `experimental.cacheTtl: 1h` writes 1 h cache, and a `SendMessage`
  resume within the hour reads it.
- P2 `scripts/study/session_spend.py`: per agent type `N`, `X`, `X / N`, cache-lifetime split, runs, cost
  units; for the main thread, context median and cost units per active day.
- P3 pilot: `dispatch-first` with existing cards in RedMesh, after the re-pin.
- P4 decision: `experimental.cacheTtl: 1h` on each card that passes the rule, or stop.

Out:

- A `cache_ttl` field in `model-policy.json` with a `build.py` check: only if P4 sets a 1 h cache on two
  cards or more.
- `subagentPromptCacheTtl: "1h"` for all subagents: by C3 it would have cost about 75M units more.
- An `at usage` subcommand; per-repo p90 and turns-over-200k in the script (the gate does not read them).
- The seed's `autoCompactWindow` (D2: keep 300000; `at init` keeps a repo's own value anyway).
- Agent teams and cross-session messaging between top-level sessions.
- A new holder card (`agents-core:workstream`): deferred. Trigger: a later study shows follow-up work the
  main thread did itself because no existing card could hold it.
- Re-pinning infra, edge-node, bootstrap and vi_cc: an owner action (C4), not part of this plan's goal.
- Repo-local fixes (paper-agent pins in project_technical_writing, edge-node PR reviews on `reviewer`).
- Anything 1.27.0 shipped: `general-purpose` routing, the recurring-check job, the brief context budget.

## Existing solutions

Searched: `docs/_plans/` (all), `plugins/agents-core/skills/{dispatch-first,subagent-protocol,execute-plan}`,
`plugins/agents-core/agents/*.md`, `plugins/agents-core/model-policy.json`, `scripts/build.py`,
`plugins/agents-core/lib/task_usage*.py`, `scripts/study/token_patterns.py`, `scripts/tests/live/study_spend.py`,
Claude Code docs (sub-agents, prompt-caching, costs, headless, scheduled-tasks, agent-teams,
cross-session-messaging).

- `dispatch-first` already has resume-by-name, the same-thread follow-up rule, fresh reviewers and
  `.local/threads/<slug>.md` results. It is off in every downstream repo checked. P3 uses it unchanged.
- `subagent-protocol` §"Model selection" already says to name the model on every dispatch from the policy;
  the explicit `model: "opus"` values seen came from sessions on 1.23.3 and older. P2's rerun checks it.
- `subagent-token-efficiency.md` (1.27.0): its open one-week rerun is served by P2 and P3.
- `task_usage.py` counts per task run; `token_patterns.py` counts behaviour patterns; `scripts/tests/live/study_spend.py`
  is a monetary guard for live tests. None reads the cache-lifetime split or gap turns.
- Claude Code: `experimental.cacheTtl` (one card, CLI 2.1.248+), per-card `autoCompactWindow` (2.1.296+,
  minimum 100000), `subagentPromptCacheTtl` (all subagents). The installed CLI is 2.1.339. Docs: `1h` is
  ignored while the subscription uses usage credits. Transcripts record
  `cache_creation.ephemeral_1h_input_tokens` and `ephemeral_5m_input_tokens`.

## Minimal path

Execution: parallel (waves: 1: P1, P2; 2: P3; 3: P4)

### P1: probe the cache and resume rules

Shape: no repo files change; one scratch repo and a scratch plugin; a probe note in the session scratchpad.

- Load the probe card as a plugin card (a scratch plugin, as agents-core cards load), not from
  `.claude/agents/`, since plugin cards ignore some frontmatter fields.
- Card with `experimental.cacheTtl: 1h`; dispatch it with a task that builds about 40k of context; wait 8
  minutes; resume with `SendMessage`; wait 8 more; resume again.
- Read its transcript: writes land in `ephemeral_1h_input_tokens`; each resume turn reads at least 90% of
  the prior context from cache. Control: the same card without the key re-writes most of it.
- Record the CLI version and whether the account was on usage credits during the probe.
- Check the thread still resumes after `/clear` in the parent and after `claude --resume` of the parent.
- Gate: if the key is ignored on a plugin card, or a resume misses the cache, P4 can only stop; P2 and P3
  still run, since the pilot's cost data stands on its own.

### P2: session spend script

Shape: new `scripts/study/session_spend.py` (about 150 lines, stdlib only), new
`scripts/tests/test_session_spend.py` with a small fixture, one line in `scripts/tests/run-all.sh`.

- Input: `~/.claude/projects` (or `--claude DIR`), `--since`, `--until`, `--repo`.
- Output per agent type: runs, cost units, `N`, `X`, `X / N`, the 1 h / 5 min split of writes, and a verdict
  per the decision rule (`keep 5m`, `move to 1h`, `move to 5m`, `1h set but writes are 5m`). For the main
  thread: context median and cost units per active day.
- Count usage once per message id; read content blocks from every line of that id (the first study
  under-counted dispatches by skipping them).
- Test: fixture transcripts with a 5 min card resumed after a gap, a 1 h card resumed after a gap, a gap
  over an hour, and a duplicate message id; expected `N`, `X` and verdicts asserted.

### P3: pilot `dispatch-first` in RedMesh

Shape: no template code; owner actions and a pilot note in this plan.

- Owner: re-pin RedMesh's project install (1.7.0) to the current release. The same fix for infra (1.25.0),
  edge-node (1.2.0), bootstrap (1.5.0) and vi_cc (1.14.0) is an owner action outside this plan.
- RedMesh: `at dispatch enable`; one week of normal work. If no resumed card reaches 20 runs, extend once to
  two weeks.
- Run `session_spend.py` on RedMesh for the week before the re-pin and the pilot week. Record per agent type
  `X / N` and runs; main context median; cost units per active day.
- Pass: main context median drops by at least 30% and cost units per active day do not rise. Fail: report
  and stop; P4 does not run.

### P4: set the cache by the rule

Shape: one frontmatter line per qualifying card, `CHANGELOG.md`, a release; nothing else.

- Each card with `X / N >= 0.75` over at least 20 pilot runs: add `experimental.cacheTtl: 1h`. Confirm
  `build.py` renders the Codex file without it and `build.py --check` and `run-all.sh` pass.
- No card qualifies: record "no card qualifies" here and stop.
- `scripts/release.sh <next>`; owner re-pins the pilot repo; rerun `session_spend.py` after a week and check
  that each moved card's writes are 1 h and its `X / N` stays at or above 0.5.

## Done when

- P1 probe note records the 1 h split and resume cache reads, CLI version and credit state.
- `session_spend.py` and its test pass in `run-all.sh`.
- RedMesh is re-pinned; the pilot verdict is written in this plan.
- P4: either qualifying cards moved, released, and checked a week later; or "no card qualifies" recorded.

## Decisions

- D1 (owner, 2026-12-08): pilot in RedMesh.
- D2 (owner, 2026-12-08): keep the seed's `autoCompactWindow: 300000`; revisit if the pilot's main context
  still passes 200k.

## Risks and unknowns

- `experimental.cacheTtl` is documented but untested on a plugin card; P1 decides.
- `1h` is ignored on usage credits: a week on credits shows 5 min writes on a 1 h card. The verdict
  `1h set but writes are 5m` flags it.
- User reports say a `SendMessage` resume can miss the cache or fail with "No transcript found"; P1 tests both.
- The pilot changes two things at once: the re-pin to the current release and `dispatch-first`. The
  baseline week is before the re-pin, so the pilot shows their joint effect. Enough for the go decision;
  not for crediting either alone.
- One week in one repo may give under 20 runs for some cards; those stay on 5 min.

## Critique history

- 2026-12-08 plan-critic round 1: REVISE (composite 2.8). Findings: `R / W` reads about 0 on a working 1 h
  card, so the pass check and the switch-back rule would misfire; C3 was measured with `dispatch-first` off;
  the holder's review-loop use conflicts with fresh reviewers; P1 missed the plugin-card, CLI-version and
  usage-credit checks; `test_study_spend.py` exists and `run-all.sh` must change. Resolution: one metric
  `X / N` valid on both cards; pilot existing cards first and make the holder conditional; reviewers
  excluded; P1 checks added; script and test renamed, `run-all.sh` in P2's Shape, outputs cut to what the
  gate reads.
- 2026-12-08 plan-critic round 2: PROCEED (composite 3.2; assumptions 3, scope 3, existing 4, minimalism 3,
  uncertainty 3). Recommended: count `X` as reads plus writes so a 1 h card that misses its cache does not
  read 0; the holder branch was untestable from the pilot; four re-pins were outside the goal; no rule for
  under 20 runs. Resolution: all four taken; the holder card moved to Deferred with its trigger.

## Execution log

- [x] P2 done. Base 979be81. Files: scripts/study/session_spend.py, scripts/tests/test_session_spend.py,
  scripts/tests/run-all.sh. Review PASS (0 blocking, 3 minor, see docs/_plans/_runs/cache-ttl-holders/phase-2/followups.md).
  Checks passed (test_session_spend.py, run-all.sh).
- [x] P1 done: PASS, see docs/_plans/_runs/cache-ttl-holders/p1-probe.md. 1h card resumes read 99.6% and 99.9% of ~80k context from cache (writes under 400); the 5m control re-wrote ~77k per resume.
- [ ] P3: baseline recorded (p3-baseline.md); waiting on owner re-pin of RedMesh.
