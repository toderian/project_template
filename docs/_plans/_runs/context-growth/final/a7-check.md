# Acceptance criterion A7: private-term search

Date: 2026-12-25. Result: PASS, no real hit remains in what is committed.

Scope: added lines of `git diff 382ae54 --cached` (the whole series plus the final repair), every new or
modified file of the plan and the run directory that the closeout stages, and the commit messages since
`382ae54`.

Command shapes: directory names of the sibling and parent-level checkouts on this machine, each matched as a
whole word without regard to case; plus three patterns for session-specific paths, session ids (UUID form) and
e-mail addresses other than the `noreply` co-author address. The names are not written to any file here.

Terms searched: 134 names and 3 patterns.

First run: 17 hit lines.

| Lines | Kind | Resolution |
|---|---|---|
| 7 | Repair item labels of this run that collide with a short directory name | false positive |
| 1 | Test fixture address in a reserved `.invalid` domain | false positive |
| 1 | Made-up all-zero session id in a test | false positive |
| 8 | One saved file under `replies/`: a summary of the coordinator session, not a worker reply, with owner messages, session paths and other project names | real; the whole file was moved out of the run directory and is not committed |

Second run: 9 hit lines, all of them the false positives above.
