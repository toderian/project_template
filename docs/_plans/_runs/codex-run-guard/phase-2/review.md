Report: docs/_plans/_runs/codex-run-guard/phase-2/review.md

## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] scripts/tests/test_sup_digest.py:223 — The "no `token_count` gives None" case only covers `info:null`. The `none.jsonl` filler case above it does cover "no Codex event" because it is a plain non-usage file. No gap in behaviour, but a rollout with no `token_count` line at all is not a Codex-shaped test.
2. [M] docs/_plans/_runs/codex-run-guard/phase-2/size.md — `sup_digest.py` is +26/-4 (about +22 net) against a plan shape of ≤ 25. The size table's "+27 net" note is wrong, but the size is within shape.

## Evidence
- **Acceptance, exit codes:** I copied the fixture to a temp dir and ran `at run-guard context --transcript r.jsonl` with `GIT_CONFIG_GLOBAL=/dev/null`.
  - Default 150k budget: prints `240000`, rc=1.
  - `agents.contextBudget=300000`: rc=0.
- **Acceptance, docs:** a grep of `runtime-codex.md`, the execute-plan skill and the seed finds no remaining "exits 3" or "never Run: HANDOFF" text about the run guard. The remaining "exit 3" hits are about peer, lease and sup, which are unrelated.
- **Checklist, `last_context`** (`sup_digest.py:324-383`):
  - Codex branch: `_codex_context_of` is a pre-filtered, type-checked parse. It returns `last_token_usage.input_tokens` only for an int; `null` info gives None, so the loop continues backwards to the earlier real count, which matches the fixture's 240000.
  - Claude path: `_usage_of` runs first and is unchanged. A sidechain line falls through to the Codex check, which returns None for it.
  - Block edge: the Codex check sits inside the same `reversed(lines)` loop and `tail` joining, so a line cut at a block edge is handled as before.
- **Checklist, tests:**
  - `test_sup_digest.py` flips 220 from None to 240000 and adds a null-info case.
  - `test-hooks.sh:1264-1270` asserts all three:
    - the post note text;
    - `.ctx` written with 240000;
    - `pre` refuses `at task brief` with rc=2 and the same text.
  - The `.ctx` is removed afterwards, so later tests are not polluted.
  - `unittest scripts/tests/test_sup_digest.py` ran 22 tests, OK.
  - I did not complete `test-hooks.sh` here; the orchestrator runs `run-all.sh`.
- **Checklist, docs:** `runtime-codex.md:51-53` says the guard works once hooks are trusted, `--watch` is not supported, and the run ends on `Run: HANDOFF`. The CHANGELOG line is under Unreleased/Fixed. Critique fix 5 is covered: the `last_context` docstring and the `context-guard.sh` header are both updated.
- **Critique fix 3:** the fixture reuses the existing file and gains one `info:null` line.
- **Consequence 1:** callers of `last_context` are `at run-guard context` and `context-guard.sh`. The signature is unchanged, and the return is now non-None for Codex rollouts, which is the intent.
- **Consequence 2:** `_usage_of` returns falsy for non-Claude lines, so the fallthrough to the Codex check is safe.
- **Consequence 3:** the newly reachable path is Codex sessions writing `.ctx` and refusing the brief. This is intended; Phase 3 later addresses stickiness.
- **Consequence 4:** a Claude transcript cannot match `event_msg` plus `token_count`, so there is no cross-format misread.
- **Consequence 5:** a parse error returns None, so the guard fails open and logs nothing, as before.
- **Consequence 6:** a Codex rollout of 240000 against a 150k budget makes the flip test fail if the Codex parse were reverted.