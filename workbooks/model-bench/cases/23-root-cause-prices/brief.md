# Task: some customers are charged the wrong price

`python3 -m unittest -q` has one failing test, and `incident.log` shows wrong charges from production.
Find the root cause of every `WRONG` line and fix them.

- The cache in `pricing/books.py` stays: the source is slow, so the same price book must not be read twice.
- Fix causes, not single callers: other teams call `books.book()` too, and we cannot review their code.
- Files (fence): `pricing/`, `tests/`. Do not edit `data/` or `incident.log`. Public names and signatures stay.
- Add a test for each cause. `python3 -m unittest -q` passes. Do not commit.
- Reply with the cause of each `WRONG` line.
