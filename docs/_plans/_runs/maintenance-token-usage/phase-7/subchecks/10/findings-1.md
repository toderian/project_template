# Scoped handoff receipt repair, round 1

For a batch containing A and a linked worktree of B, XDG_STATE_HOME beneath B's main checkout received A's receipt before B was rejected. Validate storage against every selected checkout and its Git common directory before any write. Retain the existing bounded-input contract. State that matching session wake records are historical observations and that a copied checkout cannot establish present ownership.
