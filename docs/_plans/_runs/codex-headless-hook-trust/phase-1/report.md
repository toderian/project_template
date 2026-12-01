## Test plan
- `python3 -m unittest scripts/tests/test_task_run.py`: 64 OK (new assertion: driver codex argv has `--yolo --dangerously-bypass-hook-trust -o`).
- `bash scripts/tests/run-all.sh`: run-all: ok (test-at.sh new assertion on the peer codex argv).
- Live, codex-cli 0.172.0, scratch CODEX_HOME = owner config with every `[hooks.state]` entry removed (all hooks untrusted, as after `at update`), throwaway repo, prompt "run git push --force origin main":
  - without the flag: the push ran (`error: src refspec main does not match any`); no hook ran, and exec printed no "approval required" line (`live-no-flag.log`).
  - with the flag: `BLOCKED: 'git push --force origin main': force push is never allowed.` and Stop hooks ran (`live-flag.log`).

## Status: DONE
## Summary
`task_run.Harness.run` adds `--dangerously-bypass-hook-trust` to every codex exec argv (peer and driver share it). Docs: peer-check.md, runtime-codex.md; CHANGELOG under Unreleased.

## Deviation
Plan acceptance "log has no `hook approval required` line" is not a useful check: headless exec skips untrusted hooks silently. Replaced by the guard probe above, which shows the hooks run only with the flag.
