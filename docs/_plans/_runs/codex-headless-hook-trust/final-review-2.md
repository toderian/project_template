## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] docs/_plans/codex-headless-hook-trust.md:78 — The "flag renamed or removed" risk says "the live run at release catches it". It does not. `scripts/tests/test-codex-live.sh` makes no model call and never runs `codex exec` (check.yml: "makes no model call"). Its CI matrix also still pins 0.147.0 as the minimum, and nobody has checked that 0.147.0 has this flag. If a Codex upgrade drops the flag, release passes, and every peer and driver dispatch then fails loudly with "codex exited 2". Either correct the sentence or add `codex exec --help | grep -q -- --dangerously-bypass-hook-trust` to test-codex-live.sh.
2. [M] docs/_plans/codex-headless-hook-trust.md:62-66 — The plan's Checks and Acceptance sections still name the `grep -c 'hook approval required'` live check, and no `at peer run` was done. Only the execution log says the check was replaced by a direct `codex exec` probe. That probe is the stronger evidence: live-flag.log shows the force push blocked with the flag, and live-no-flag.log shows it run without the flag. Even so, someone reading only the acceptance list sees a check that never ran.
## Evidence
- Goal: the flag was added once, in `Harness.run` (plugins/agents-core/lib/task_run.py:260-262). `at peer run` builds its dispatches through `task_run.Harness` (peer.py:332, 403), so both entry points get the flag.
- Interactive behaviour is unchanged: no other code path changed. The installed codex-cli 0.172.0 lists `--dangerously-bypass-hook-trust` under `exec --help`.
- Consequence 1, every headless start: I grepped the repo for `codex exec` and `"exec"` in *.py, *.sh and plugin docs. The only process builder is task_run.py:260. at.py calls `codex` only for `plugin`/`marketplace` subcommands. The skill docs forbid starting `codex exec` by hand (execute-plan SKILL.md:251, peer-check.md:132).
- Consequence 2, revert check: test-at.sh:1034 and test_task_run.py:153 both assert the exact substring `--yolo --dangerously-bypass-hook-trust -o`, so removing the flag or moving it fails both. I ran test_task_run.py: 64 tests OK.
- Consequence 3, docs:
  - The CHANGELOG states the symptom, both commands, the all-hooks scope and that `/hooks` is still needed interactively.
  - peer-check.md:50 lists all three hook sources. runtime-codex.md:67 says "every enabled hook".
  - Both match the security review's M4 fix.
- Consequence 4, argv shape: `-C`, `-o`, `-m`, the optional `-c`, `--cyber-access-program` and the trailing `-` keep their relative order. Both fixtures parse by `index("-C")`, `"--yolo" in argv` and stdin, not by position (fake-harness.py:23-46, fake-peer.py:23-44). The fake-peer.py docstring was updated.
- Consequence 5, what newly runs: every enabled hook now runs in headless runs, including `~/.codex/hooks.json`, other plugins and the checkout's `.codex/`. Each run also prints a warning to stderr. The CHANGELOG, peer-check.md and the plan's risks state this, and the plan names shared checkouts and persistence. Sec M1 and M3 have explicit `Ruling:` lines (parked, with the cost named).
- Stderr side effect: the warning goes to the start of stderr. `DispatchError` keeps only the last 400 characters (task_run.py:269), and the reply comes from the `-o` file, so parsing is unaffected.
- Quality: the change adds no state, flags, retries or locks. A comment gives the reason. Code net +3 lines, no size flags, and no simpler design gets the same result.
- Live evidence: phase-1/live-flag.log shows `PreToolUse` blocking `git push --force` with the flag. report.md records that without the flag, headless exec skipped the hook and the force push ran.

Report: docs/_plans/_runs/codex-headless-hook-trust/final-review-2.md