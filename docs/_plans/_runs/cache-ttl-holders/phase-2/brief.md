# Brief: P2 session spend script (plan docs/_plans/cache-ttl-holders.md)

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


## Checks

- `python3 scripts/tests/test_session_spend.py`
- `bash scripts/tests/run-all.sh`

## Scope fence

- `scripts/study/session_spend.py`
- `scripts/tests/test_session_spend.py`
- `scripts/tests/run-all.sh`

## Orchestrator notes

- Stdlib only. Repo rules: AGENTS.md.
- Match style of `scripts/study/token_patterns.py`, an existing `scripts/tests/test_*.py`, and how `run-all.sh` lists STEPS.
- Transcript layout: `~/.claude/projects/<encoded-cwd>/<session>.jsonl` is the main thread; subagents under `<session>/subagents/agent-*.jsonl` (verify on disk). Agent type is in a sibling meta file or the first line (verify).
- Usage fields: `message.usage.{input_tokens,output_tokens,cache_read_input_tokens,cache_creation_input_tokens,cache_creation.ephemeral_1h_input_tokens,cache_creation.ephemeral_5m_input_tokens}`.
- Cost units: input x1, 5m write x1.25, 1h write x2.0, read x0.1, output x5.
- Do not commit; the orchestrator commits.

## Report contract

Per `agents-core:subagent-protocol`: end with a status block (`## Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, `## Summary:`), the files changed (absolute paths), and the checks run with command, exit status and result.
