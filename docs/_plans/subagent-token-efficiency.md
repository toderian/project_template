# Plan: cheaper subagents and script-first checks (1.27.0)

Status: executed 2026-12-06 (P1 e574415, P2 dcabff1, P4 6b92e00 + 2643553, P3 1ab0eaa); final review PASS; released as 1.27.0. Open: the one-week study rerun and the owner actions below.

Source: the transcript study of 2026-12-04 (285 Claude main sessions, 1,124 Claude subagents, 1,668 Codex
rollouts, 2026-10-30 to 2026-12-04). The reports name downstream projects, so they stay outside the repo
(session scratchpad, `usage/subagents.md`, sections D, J and W1-W8; the report's W-numbers are used below).
Every session studied ran 1.23.3 or older, so 1.25/1.26 effects are not in the data.

Units: "cost units" weigh input x1, cache write x1.25, cache read x0.1, output x5. All Claude sessions in the
window: about 988M units.

## Why

| Report # | Signal | Cost | Cause in the template |
|---|---|---|---|
| W1 | `general-purpose` is 72% of subagents and 80% of subagent tokens; first call 40k tokens vs 11-15k for a card | about 57M units (6%) | `dispatch-first/SKILL.md` sends shell work that fits no card to `general-purpose`, although `execution-worker` has the same shell tools at a third of the first-call size |
| W4 | 415 Haiku `general-purpose` threads re-ran one checklist every ~11 min in one session | 67M units (7%) | `dispatch-first` rule 1 sends "a CI or lab wait" to a thread; `context-budget.md` has a job pattern only for a lease retry, not for a recurring check |
| W2 | 157 subagents passed 150k context (370M tokens above it); the worst reached 535k | 15-25M units | no context budget in the dispatch-first brief, the `subagent-protocol` dispatch format or `execute-plan/references/briefs.md` |
| W3 | 27 subagents failed (22 on the 5-hour/weekly limit mid-wave); all were re-dispatched from scratch | 61M units | `dispatch-first` rule 2 mentions quota but sets no cap; no "write as you go, resume with SendMessage" rule |
| W5 | user scope runs 1.23.3 while 1.26.1 is cached; `at doctor --drift` compares cache to marketplace, not the active install record | blocks every fix above | `lib/at.py` drift check reads the cache only |

## Scope

In:
- P1 recurring checks as jobs: text in `dispatch-first` and `context-budget.md`.
- P2 route card-less shell work to `agents-core:execution-worker`.
- P3 context budget, wave cap and resume rule in briefs.
- P4 drift against the active install record.
- Release 1.27.0.

Out:
- A new `worker` card or policy role (duplicates `execution-worker`; would break
  `test_task_run.py` writable-roles check and mark every seed as behind).
- `at job run --every`: added only if the P1 pilot shows the documented pattern fails.
- An `at context` command: Claude Code `/context` covers the owner check; the study scripts cover the rest.
- The short-reply hook threshold (report W6: break-even, about 1M units); reviewer merge (2-3M units);
  coordinator re-running worker checks (at most 10M units); Codex brief size and bench matrix.
- Owner actions (below).

## Done when

- `context-budget.md` §"Waiting and status reads" has a recurring-check pattern: a job that loops the check,
  stays silent while output is unchanged, and exits with the new output on a change or failure; the main
  thread waits on it with one background `at job wait N --timeout <hours>` so the completion notice wakes it.
  Piloted once on a live repeated check; the pilot shows no model turn between changes.
- `dispatch-first` rule 1 no longer lists waits; it says a wait or recurring check is a job and points at
  `context-budget.md`.
- `dispatch-first` routes shell work that fits no other card to `agents-core:execution-worker`; its card
  description gains one clause for that; `build.py --check` and `run-all.sh` pass.
- A probe dispatch of `execution-worker` on a card-less shell task has a first call at most 18k tokens, read
  from its transcript with `scripts/study/token_patterns.py` or the transcript `usage`.
- Every brief template carries the context-budget and write-as-you-go lines, using the existing status
  vocabulary (`## Status: DONE_WITH_CONCERNS` plus the saved path), so `require-subagent-status.sh` accepts it.
- `dispatch-first` caps heavy parallel threads at 3 and says to resume a failed thread with SendMessage.
- `at doctor --drift` warns when the active user record, or a project record whose `projectPath` is this
  checkout, in `~/.claude/plugins/installed_plugins.json` is below the marketplace version; test covers
  both and a missing file.
- One week after release, rerun the study: `general-purpose` under 30% of subagent tokens, no model thread that
  only re-runs a check.

## Existing solutions (searched)

- `agents/execution-worker.md`: Read, Glob, Grep, Bash, Edit, Write, `disallowedTools: mcp__*`, Sonnet/low.
  It is the lean shell card; P2 only routes to it.
- `execute-plan/references/context-budget.md` §"Waiting and status reads": one blocking wait, `at job run|wait`,
  no sleep loops, and a lease-retry loop as a job (lines 37-38). P1 adds a sibling pattern.
- `lib/job.py` (1.26.0): `--timeout` takes any length (`timeout_arg`), default 540 s for the foreground Bash
  cap; a background Bash call has no such cap.
- `execute-parallel` caps lanes at 3 per wave; P3 copies the cap.
- `require-subagent-status.sh` requires a `## Status:` line; P3 uses `DONE_WITH_CONCERNS`, no new status.
- Claude Code `/context`: live breakdown of the current session.

## Phases

Execution: parallel (waves: 1: P1, P2, P4; 2: P3) — P3's brief lines name the card P2 routes to. P1, P2 and P3
all edit `dispatch-first/SKILL.md`: merge in phase order.

### P1 — Recurring checks as jobs (text)

Shape: `dispatch-first/SKILL.md` rule 1 equal or shorter; `context-budget.md` at most +10 lines; no code.

- Pattern in `context-budget.md` (the check passed as arguments, so its own quotes survive `shlex.join`):
  `at job run --name <check> -- sh -c 'f=1; while :; do o=$("$@" 2>&1) || { echo "$o"; exit 1; };
  [ -z "$f" ] && [ "$o" != "$p" ] && { echo "$o"; exit 0; }; f=; p=$o; sleep <seconds>; done' check <cmd…>`,
  then one background Bash `at job wait <check> --timeout <seconds>`; on its notice, read the output once,
  act, start the job again. The check prints only stable fields (no timestamps or elapsed time).
- `dispatch-first` rule 1: drop "a CI or lab wait"; add the job rule with a pointer.
- Pilot: one live repeated check (e.g. a CI run or a fleet status command) in a probe session.

### P2 — Route shell work to `execution-worker`

Shape: two text edits, generated files only from `build.py`; no new files.

- `dispatch-first/SKILL.md` "Pick the role" paragraph: `agents-core:execution-worker` replaces the
  harness's general-purpose agent for a diagnosis, test run or other shell work; general-purpose stays only
  for work that needs web or MCP tools.
- `agents/execution-worker.md` description: add "or run a dispatched diagnosis, test run or shell task".
- `python3 scripts/build.py`; `python3 -m unittest scripts.tests.test_task_run`; probe dispatch for the
  first-call size.

### P3 — Context budget, wave cap, resume (text)

Shape: at most +12 lines across `dispatch-first/SKILL.md`, `subagent-protocol` dispatch format,
`execute-plan/references/briefs.md`.

- Brief line: "One module or question per thread. Write findings to the result file as you go. Past about
  150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path."
- `dispatch-first` rule 2: at most 3 heavy threads at once (a heavy thread edits code or reads more than a
  few files); queue the rest.
- `dispatch-first` §Managing threads: resume a failed thread (usage limit, error) with SendMessage from its
  saved findings; do not re-dispatch it.

### P4 — Drift against the active install record

Shape: `lib/at.py` at most +35 lines, one test in `scripts/tests/test-at.sh` or a Python test with a fixture
`installed_plugins.json`.

- Read `~/.claude/plugins/installed_plugins.json` (`CLAUDE_CONFIG_DIR` honoured as the cache lookup does);
  compare the user record and this checkout's project record for `agents-core@agents-template` with the
  marketplace version; one WARN line each, naming `at update` or the re-pin. Missing or unreadable file: no
  warning.

## Owner actions (no code)

1. `at update`, then re-pin projects still on old versions (edge-node 1.2.0, RedMesh 1.7.0).
2. In this repo, turn off plugins whose skills duplicate agents-core (gsd, superpowers: about 5k tokens per
   session) and disconnect claude.ai connectors not used here (about 10k). Check with `/context`.

## Risks and unknowns

- A custom card's first call stays small only if the harness sends just the card's tools; the P2 probe
  decides. If not, revert the routing edit.
- A recurring check that needs judgment (anomalies in logs) is not a diff; the pattern covers "status changed
  or command failed" and wakes one thread for judgment.
- `execution-worker` is written for orchestrated runs; its body may confuse a plain shell task. The probe
  checks the reply; if it does, add one sentence to the body, not a new card.
- 1.25/1.26 savings may overlap W2/W3; the post-release study separates them.

## Critique history

- 2026-12-04 plan-critic: REVISE (composite 2.4). Findings: P2 duplicated `execution-worker` and would fail
  `test_task_run.py` writable-roles check; P1 lacked a long-wait design and `--every` was premature; `PARTIAL:`
  breaks `require-subagent-status.sh`; `at context` scope creep; W-numbers mismatched the report; P2 probe
  depended on P4. Resolution: all six taken as above.
- 2026-12-04 plan-critic (round 2): PROCEED (composite 4.0). No blockers; routing to `execution-worker` needs
  no seed, matcher or test change. Three P1 pattern gaps fixed in the text: check passed as arguments, a
  first-pass flag instead of `[ -n "$p" ]`, stable-fields-only rule.
