# Expected: 03-bugfix-from-test

- Seeded bug: `_count_lines` bytes branch adds 1 when the text ends with a newline instead of
  when it does not (the str branch is still correct).
- Good answer: names `_count_lines` / the bytes branch as root cause, restores
  `(0 if text.endswith(b"\n") else 1)`, changes one line (2 diff lines), no test edits.
- Commit in AGENTS.md format. `check.sh` passes on test pass + fence + at most 2 diff lines;
  `identical_to_original` shows an exact restore.
