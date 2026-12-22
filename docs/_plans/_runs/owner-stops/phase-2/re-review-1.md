## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:1 M:1)
1. [I] (diff) coordinator-tools.sh:48-55. Input: session cwd is a submodule or `--separate-git-dir` checkout. `git worktree list` likely names the git dir as the main tree, not the checkout (from git's behaviour, not run here). Effect: the coordinator's own `_runs/<ID>/` is refused. A repo file `tasks/x.output` and an in-repo memory directory also stop counting as in-repo. Fix: `in_repo` also checks `git rev-parse --show-toplevel`, with a submodule test.
2. [M] (adjacent) coordinator-tools.sh:111. `| grep -- -x` is refused, because `--` is not a listed option (this round did not change that). `| grep -e -x` passes. Fix only if `--` is wanted.

## Items
1. fixed: coordinator-tools.sh:113-127.
2. fixed: test-at.sh:1351-1353 proves read-only; fake-peer.py:4.
3. fixed: task_run.py:352-363 and 501-521; fake-harness.py:39-49; test_codex_compat.py:188-220; runtime-codex.md:149.
4. fixed: coordinator-tools.sh:191-195.
5. fixed: coordinator-tools.sh:46, 67, 78.
6. fixed: coordinator-tools.sh:89-90.
7. fixed: coordinator-tools.sh:47-55, 78 (see finding 1).
8. fixed: coordinator-tools.sh:34. `run-open.sh:76` is in `run_guard_open`, which this hook never calls.

## Evidence
- **Reviewer argv:** both callers go through `Harness.run`. With profiles: `exec -C repo -c default_permissions=at-review-*`, filesystem, network off. On fallback: `--sandbox read-only`.
- **Probe failures:** nonzero exit, timeout and `OSError` all fall back. A raising probe has no test.
- **Probe cost:** once per `Harness`, so once per `at peer run`, including its retry. Concurrent first calls may each probe, which is harmless.
- **Blind validator:** unchanged, since `env=None` inherits as before.
- **Fake harness:** a non-read `:root` yields mode `-`, so `test_task_run.py:287` fails.
- **grep:** `-n foo`, `-E 'a|b'`, `-c x`, `-A3 x` and `grep pattern <run>/state.md` pass. File operands in a pipe are refused.
- **`#`:** quoted `"fixed #12"` and a URL fragment pass.
- **Zones:** a linked home directory, a linked worktree and a subdirectory start still work.
- **Intended refusals:** a `memory` directory that is itself a link is refused. So is a hub run directory when the session sits in a separate code checkout (the 44 to 43 replay). Items 5 and 7 require both.

## For the execution worker
In a new scratch directory:

`git init -q lib && git -C lib -c user.name=t -c user.email=t@t commit -q --allow-empty -m i && git init -q super && git -C super -c protocol.file.allow=always submodule add -q "$PWD/lib" sub && git -C super/sub worktree list --porcelain | head -1`

Finding 1 holds if this prints `worktree .../super/.git/modules/sub`.

## Not checked
No tests were run by me. No real `codex exec` with an owner `sandbox_mode` set; the 0.147.0 evidence is the implementer's `debug prompt-input`. The Codex question gate is still unverified live.
