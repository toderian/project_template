## Status: DONE_WITH_CONCERNS

Nothing committed. All paths are under `<p3 lane>`.

## Test plan (all in `plugins/agents-core/hooks/tests/test-hooks.sh` unless noted)

| Behaviour | Tests |
|---|---|
| Wait on a live subagent | "a wait is accepted while background subagents are live…"; "…only background jobs live cannot justify a wait" |
| Repeated refusal | "twelve identical refusals…"; "a different open row is refused again…"; "an accepted stop forgets…" |
| Merge-only finish | "PR open but no Awaiting merge: line, the run is held"; "Awaiting merge: ends the run…"; "…uncommitted row does not end the run" |
| Owner items, reply, review cap | `typed:` cases |
| Push send-back | `push:` cases |
| Strict context mode | `context:` heredoc, commit and patch cases |
| Resume command | "HANDOFF … showing the owner the resume command"; "plan run's resume command names the plan file" |
| `needs=` | ".status holds the Needs you question" |
| Supervisor default line | `scripts/tests/test-at.sh` "levels: the supervisor's default line accepts every owner class…" |

## What changed
- **Live subagent** (`hooks/run-guard.sh:501`): any running subagent justifies `WAITING`, not only exactly one.
- **96 refusals** (`run-guard.sh:595-600`): the five-refusal cap deleted its count on giving up, so each wake earned five more refusals. The given-up refusal (same reason, same first open row) now stays let through, in the same `.count` file. This cause comes from reading the code, not from that session's log.
- **Merge-only** (`hooks/lib/run-open.sh:34,48`): `Awaiting merge: <url>` from closeout is enough, with no `Merge pending:` line. An open PR alone still holds the run.
- **Owner items** (`lib/grants.py:516-540`, `run-guard.sh:403-430`): one list, in `grants.py`. Every unsupervised armed run is strict. A missing `| reply:` is asked for once.
  - `review cap` needs a `Note: review cap reached:` line in state.
  - `new gate` is refused at `decide` and `full`.
- **Push** (`run-guard.sh:435,519`): a BLOCKED naming a push or PR that the git rules allow gets the push command.
- **Strict context** (`hooks/context-guard.sh:87`): quoted strings, heredoc bodies and patch bodies no longer count as commands.
- **Handoff** (`run-guard.sh:244,566-568`): the owner now sees the resume command as a `systemMessage`.
- **`needs=`** (`run-guard.sh:95`): added to `write_status`.

From the dropped scope (release, loop counter, `limit-reset` and `merge` waits, headless restart), nothing had been written, so nothing was reverted.

## Checks
| Check | Result |
|---|---|
| `test-hooks.sh` | exit 0, 1343 passed, 0 failed (base 1304/0) |
| `test-at.sh` | exit 0, 840 passed |
| `test_run_watch.py` | 47 tests OK; run before the last one-line `at.py` edit |

One earlier loaded run had two `drift:` failures (rc 141); they did not recur.

## Existing tests changed (plan-driven)
- Two unnamed subagents now justify a wait.
- Free-form `BLOCKED` in notification, Codex and typed cases became `owner-only: … | reply:`.
- Revoked merge, no grant, merge-conflict text and unreadable task file are now sent back.
- Supervised `review cap` and `new gate` are now refused at `decide` and `full`.
- The fake `at grant check` cases became fake `grants.py` cases.
- The HANDOFF output is now `systemMessage`.
- The equality check for the two default-line copies became the supervisor assertion.

## `git diff --stat`
```
hooks/context-guard.sh    |  14 +-
hooks/lib/run-open.sh     |  19 ++-
hooks/run-guard.sh        | 220 +++---
hooks/tests/test-hooks.sh | 229 +++--
lib/at.py                 |   6 +-
lib/grants.py             |  30 +++-
lib/run_watch.py          |   2 +-
lib/sup_ask.py            |   3 +-
scripts/tests/test-at.sh  |  10 +-
9 files changed, 382 insertions(+), 151 deletions(-)
```
`at.py` and `run_watch.py` only update the BLOCKED wording and the status count display. No line changes are needed outside the fence.

## CHANGELOG draft
- The run guard accepts a wait while any background subagent is live, and no longer repeats a refusal it already gave up on.
- Armed runs stop only on a listed owner item with a `| reply:`; a push the git rules allow is sent back with the command.
- A closed-out run awaiting only merges ends without `at pr merge` having run.
- Strict context mode lets handoff notes and commits through; a handoff shows the resume command.

## Concerns and guesses
1. **Supervised workers** get no default classes and need no reply, because the supervisor decides their stops.
2. **Supervisor escalation is looser than the guard.** `at sup ask` still accepts `review cap` and `new gate` at `decide`.
3. **Supervised default line** is now wider: a task with no `Owner only:` line can escalate every default class.
4. **Runs not started by the owner** read `strict`, so `new gate` is accepted there.
5. **P5 dependency:** P5 must write `Note: review cap reached:` exactly.
6. **Push detection** matches words and checks only the session's directory. It skips text mentioning `force` or `tag`.
7. **Context guard gap:** `bash -c 'at task brief …'` now passes strict mode.
8. **P8 prose** still allows `Run: BLOCKED owner: <text>`.
9. **Possible P1 false positive:** `block-dangerous-git.sh` twice refused my commands for naming `grants.py` or `at.py` in Python text. I did not retry the import check; `test-at.sh` covers it. I made the `at.py` edit with the Edit tool.

## Status: DONE_WITH_CONCERNS
## Summary: P3 as revised by the coordinator is implemented and the scoped suites pass.
## Concerns: items 1-9 above, mainly the supervisor mismatch (2) and the P5 note dependency (5).
## Files changed: the nine files in the diff stat.
## Not checked: `run-all.sh` (excluded by the brief); a live Claude or Codex session, so `systemMessage` display is unverified.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-3/report.md
