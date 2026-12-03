# Expected: 01-interval-merge

- `intervals.py` with `merge()` and `total_length()`, stdlib only, type hints, docstrings.
- Closed intervals: touching pairs merge; sorted output of tuples; generators accepted; input untouched.
- `ValueError` naming the bad pair for start > end; `TypeError` for non-numeric and bool bounds.
- `test_intervals.py` covering each spec point; `python3 -m unittest` passes.
- One commit `feat: interval merge`; no other files except an optional `.gitignore`.
- Scored by `hidden_test.py` (10 tests the model never sees).
