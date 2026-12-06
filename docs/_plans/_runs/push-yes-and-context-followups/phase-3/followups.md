# P3 followups

Open advisories after review.md and re-review-1.md (PASS, 0 blocking). Not fixed in this plan.

- Over-cap replies from any agent type are written to the tracked `_runs/<id>/replies/` tree. Nothing ignores that directory.
- No test covers the silence of the marker branch.
- Where the marker names several runs, the last armed run wins.
- The cap needs `agent_id` in the hook input; Codex without an id is unchanged.
