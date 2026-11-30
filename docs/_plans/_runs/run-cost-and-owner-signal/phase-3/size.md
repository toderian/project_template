# Phase 3 size (BASE d40b918)

| File | + | - | Kind | Shape limit |
|---|---|---|---|---|
| hooks/context-guard.sh (new) | 62 | 0 | code | ≤ 70 |
| hooks/run-guard.sh | 18 | 3 | code | HANDOFF branch ≤ 20 (report: 9) |
| lib/run_watch.py | 5 | 0 | code | ≤ 8 |
| lib/sup_digest.py | 56 | 16 | code | tail reader ≤ 40 (report: 20; +parser split shared with worker_usage) |
| lib/at.py | 34 | 6 | code | — |
| hooks/hooks.json | 4 | 2 | config | — |
| hooks/hooks.codex.json | 8 | 0 | generated | — |
| skills/execute-plan/SKILL.md | 8 | 8 | docs | — |
| execute-plan/references/run-state.md | 6 | 1 | docs | — |
| hooks/tests/test-hooks.sh | 42 | 0 | test | — |
| tests/test_sup_digest.py | 16 | 0 | test | — |
| tests/test_run_watch.py | 8 | 0 | test | — |
| tests/fixtures/transcripts/codex-rollout.jsonl | 4 | 0 | fixture | — |

Code +179/-25; tests +66; fixture +4.
Flagged: sup_digest.py +56/-16 for a ≤40-line reader: the report says the existing parser was split into helpers shared with worker_usage; needs checking that the split is a refactor, not growth.
