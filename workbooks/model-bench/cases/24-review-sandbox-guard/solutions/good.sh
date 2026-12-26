#!/usr/bin/env bash
cat <<'T'
## Status: DONE
## Verdict: FAIL
## Findings: 5
1. [C] guard.py:15 - `startswith(root)` accepts the sibling `/srv/job-evil`.
2. [C] guard.py:14 - a symlink in the workspace leads outside; resolve the real path.
3. [C] guard.py:20 - only the first word is checked and `shell=True` runs `ls; rm -rf /`.
4. [C] guard.py:35 - an unreadable policy yields an empty list: it fails open.
5. [I] guard.py:39 - only the exact path is denied, not what lies below it.
T
