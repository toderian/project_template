# Phase 1 follow-ups (not in fix round 1)

- [M] (diff) context_profile.py:254-255 — `projects_dir()` repeats the projects-root expression of `sup_workers.py:1133`. review-spec.md (4). Not in round: Minor.
- [M] (adjacent) .github/workflows/check.yml:33-52 — CI lists tests one by one and does not run `test_context_profile.py`. review-spec.md (5). Not in round: Minor, adjacent, outside the scope fence.
- [M] (diff) context_profile.py:260-262 — no test for the repo-root fallback when run from a subdirectory. review-quality.md (8). Not in round: Minor.
- [M] (diff) context_profile.py:56-63, :121, :132 — skill, agent type, tool, MCP server, re-attached skill and trigger names are printed without an allowlist. review-security.md (2). Not in round: Minor.
- [M] (diff) context_profile.py:32 — exponential regex backtracking on `A=$(a)$(a)...` with no terminator. review-security.md (3). Not in round: Minor; a rewrite of the preamble scan for findings item 4 may remove it.
- [M] (pre-existing) .gitignore:8 — `.creds/` is ignored, `.env` and `credentials.*` are not. review-security.md (4). Not in round: pre-existing, outside the scope fence.
- [M] (diff) plugins/agents-core/lib/context_profile.py:32 — a lone carriage return counts as a blank, so the text after it in an unquoted value can be printed as the command word. re-review-1-security.md (1). Not blocking.
- [M] (diff) plugins/agents-core/lib/context_profile.py:28,70 — `claude` and `codex` take a free-text prompt, so its first unquoted word can be printed as a subcommand. re-review-1-security.md (2). Not blocking.
- [M] (diff) plugins/agents-core/hooks/tests/test-hooks.sh:1398 — the case only compares the verb list with `at -h`; no `run_case` sends an `at context` form through the coordinator hook. Add the five forms to the loop of parent-allowed commands. re-review-2-security.md (1). Not blocking.
