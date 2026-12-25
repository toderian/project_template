# Open findings, phase 1 fix round 2

1. [I] (diff) plugins/agents-core/hooks/tests/test-hooks.sh (case "every at verb is classified for the coordinator fence") — the full suite failed because the new `context` verb was in no class. Found by `bash scripts/tests/run-all.sh`. Fix: add `context` to `cl_verbs`.
