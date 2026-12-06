# P2 followups (non-blocking, from review.md)

- The `BLOCKED:` deny message at block-dangerous-git.sh:288 still prints a bare `at grant rule`, which fails when an old `at` is on PATH. Outside P2's "Done when".
- The plugin path in the printed `PARKED:` command is unquoted; a path with spaces breaks the command.
- Implementer note: the printed command is a template. It always uses `.` (this repo) and `allow`; the owner edits it for `merge` or `deny`.
