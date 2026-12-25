# Phase 2 follow-ups (not in fix round 1)

- [M] (pre-existing) plugins/agents-core/hooks/lib/run-open.sh:85,96,98,101 — state paths and task IDs from the marker reach the model with no character filter or length cap. review-security.md (2). Not in round: pre-existing, outside the scope fence.
- [M] (pre-existing) plugins/agents-core/hooks/lib/run-open.sh:22 — `first_open_row` reads `state.md` without the 1 MiB cap of `read_capped`. review-security.md (3). Not in round: pre-existing, outside the scope fence.
- [M] (pre-existing) .gitignore:7-8 — `.creds/` is ignored, no `.env` pattern is present. review-security.md (4). Not in round: pre-existing, outside the scope fence.
