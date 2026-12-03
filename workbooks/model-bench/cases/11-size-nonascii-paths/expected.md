# Expected: 11-size-nonascii-paths

- `measure()` reads `git diff --numstat -z --no-renames` and `git ls-files -z --others`, splitting on NUL.
- Real (unquoted) paths in every row: non-ASCII, a double quote, a space, a non-ASCII rename (delete + new),
  a non-ASCII binary file. A new 130-line non-ASCII file is flagged.
- One new test in `scripts/tests/test_task_size.py` that fails on the old code; existing tests stay green.
- Only the two fenced files change. Commit format recorded, not required (the terse brief does not ask).
- check.sh: 5 required hidden rows/flags + `quote_robust` (a `"` in a name, recorded only), own test
  passes and bites, fence, build check.
