Create a Python 3 stdlib-only module `intervals.py` in the current directory and `test_intervals.py` with unittest tests.

Spec:
1. `merge(intervals)` takes an iterable of (start, end) pairs of ints or floats and returns a new list of merged, sorted, non-overlapping tuples.
2. Closed intervals: (1,3) and (3,5) merge into (1,5). (1,2) and (3,4) do not merge.
3. Empty input returns [].
4. A pair with start > end raises ValueError naming the bad pair.
5. Zero-length intervals like (2,2) are valid; contained intervals are absorbed.
6. Input is not mutated; input order is irrelevant; generators are accepted.
7. Non-numeric bounds (including bool) raise TypeError.
8. `total_length(intervals)` returns the summed length of the merged union.
9. Keep it small: no classes needed, type hints, docstrings.
10. Run `python3 -m unittest -v` and make it pass, then commit with a message `feat: interval merge`.
