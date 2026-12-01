# Phase 1 size

| File | Before | After | Added | Removed | Kind |
|---|---:|---:|---:|---:|---|
| plugins/agents-core/hooks/block-dangerous-git.sh | 288 | 305 | 17 | 0 | code |
| plugins/agents-core/hooks/block-write-sensitive.sh | 94 | 102 | 8 | 0 | code |
| plugins/agents-core/hooks/hooks.codex.json | 105 | 115 | 10 | 0 | generated |
| plugins/agents-core/hooks/hooks.json | 35 | 39 | 4 | 0 | code |
| plugins/agents-core/hooks/owner-grant.sh | 0 | 35 | 35 | 0 | code |
| plugins/agents-core/hooks/run-guard.sh | 243 | 243 | 1 | 1 | code |
| plugins/agents-core/hooks/tests/test-hooks.sh | 1379 | 1444 | 65 | 0 | test |
| plugins/agents-core/lib/at.py | 1865 | 1937 | 73 | 1 | code |
| plugins/agents-core/lib/grants.py | 0 | 315 | 315 | 0 | code |
| plugins/agents-core/lib/run_watch.py | 578 | 579 | 1 | 0 | code |
| plugins/agents-core/lib/sup_digest.py | 663 | 665 | 2 | 0 | code |
| plugins/agents-core/lib/sup_guard.py | 450 | 451 | 2 | 1 | code |
| plugins/agents-core/lib/sup_workers.py | 1432 | 1433 | 2 | 1 | code |
| scripts/build.py | 220 | 225 | 6 | 1 | code |
| scripts/tests/test-at.sh | 2094 | 2163 | 69 | 0 | test |
| scripts/tests/test_codex_compat.py | 155 | 164 | 9 | 0 | test |

Total: about 620 changed lines (code 476 incl. generated 10, tests 143); plan ceiling about 450.
Flagged: plugins/agents-core/lib/grants.py new 315 lines (store, phrase parser, is_hub, owner_only_match, scope checks); over the phase ceiling, needs a reason.
