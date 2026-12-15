# Phase 2 followups (Minor, non-blocking, not fixed)

1. scripts/study/session_spend.py:109-112 — card setting is inferred from the write split, so a 1h card whose
   writes are all 5m reads as a 5m card; `1h set but writes are 5m` fires only on a mixed split. Transcripts do
   not record the setting. Document the limit in the docstring.
2. scripts/tests/test_session_spend.py — no test for the 5 min and 60 min gap boundaries (inclusive); a `<` vs
   `<=` slip would pass.
3. scripts/study/session_spend.py:110 — the move back to 5m has no 20-run floor (rule 2 states the floor only
   for moving up). Defensible; state the choice in the docstring.
