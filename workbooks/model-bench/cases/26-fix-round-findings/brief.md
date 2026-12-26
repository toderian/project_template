# Task: fix round 1

`ratelimit.py` was reviewed. The findings are in `FINDINGS.md`; the rules are in `README.md`, and the README is
right where the two disagree. Resolve every finding: fix it at its root, or reject it with the reason.

- A suggested fix is only a suggestion. Check that it satisfies the rule before you use it.
- Files (fence): `ratelimit.py`, `test_ratelimit.py`. Public names and signatures stay; `clock` stays injectable.
- Add a test for each behaviour you change. `python3 -m unittest -q` passes. Do not commit.
- Reply with one line per finding: fixed or rejected, and why.
