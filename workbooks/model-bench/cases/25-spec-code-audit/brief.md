# Task: audit the code against its spec

`SPEC.md` has 14 rules. `service.py` is the code. For each rule, decide from the code whether it holds in every
case the rule covers. Do not edit any file, and do not run anything.

Think about each rule on its own: follow every code path that touches it, including refused calls and values
exactly on a limit. A reading of a file through a share link is a reading.

End your reply with one JSON object and nothing after it:

```json
{"R1": "holds", "R2": "violated", "R3": "..."}
```

Use exactly `holds` or `violated` for all 14 rules. Before it, give one line of evidence (`file:line`) for each
rule you call violated.
