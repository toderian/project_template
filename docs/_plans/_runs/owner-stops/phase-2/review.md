## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Spec: FAIL (criterion 1; criterion 5 not proven on CLIs without permission profiles)
Quality: FAIL
## Findings: 8 (C:2 I:2 M:4)

1. [C] (diff) <p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh:103
   - Input: `at task status X | grep /etc/passwd -e ''`, or `grep <home>/.ssh/id_rsa -e . <memory>/note.md`.
   - Effect: the hook takes the first operand as the pattern. GNU grep sees `-e` and reads it as a file. The coordinator can read any file, including repository source.
   - Fix: collect operands and drop the first only if no `-e` appears anywhere, as `sup_guard.py:362` does. Add deny tests for both roles.
2. [C] (diff) <p2 lane>/scripts/tests/test-at.sh:1351
   - Input: `bash scripts/tests/test-at.sh`.
   - Effect: it asserts `exec -C $PEER_REPO --sandbox read-only`. `peer.py:699` calls `Harness.run(writable=False)`, which no longer passes that flag, so the suite should fail. Not run here. Worker: run that command and expect FAIL on "codex runs read-only, marked as a peer".
   - Fix: update the assertion to require the profile and `":root"="read"`. Also update the `fake-peer.py:4` docstring.
3. [I] (diff) <p2 lane>/plugins/agents-core/lib/task_run.py:494
   - Input: a Codex CLI without permission profiles, with user config `sandbox_mode="danger-full-access"`.
   - Effect: if that CLI ignores the unknown `-c` keys, the reviewer can write the repository. Nothing fails closed. Untested.
   - Fix: probe or version-gate profile support. Otherwise keep `--sandbox read-only`.
4. [I] (pre-existing) coordinator-tools.sh:155
   - Input: `at update # --check`.
   - Effect: the hook sees `--check`, but the shell runs a plain `at update`.
   - Fix: refuse an unquoted word starting with `#`.
5. [M] (diff) coordinator-tools.sh:80
   - Input: a task-output link to another session's `subagents/agent-*.jsonl`.
   - Effect: exposes that transcript, with its file contents, command output and any secrets. The coordinator cannot create such a link itself.
   - Fix: narrow to `${transcript%.jsonl}/subagents/`.
6. [M] (diff) coordinator-tools.sh:50
   - Input: `memory` is itself a symlink to the repository.
   - Effect: Write and Edit into the repository pass.
   - Fix: refuse a memory directory that resolves into the checkout.
7. [M] (diff) <p2 lane>/scripts/tests/fixtures/fake-harness.py:59
   - Input: a profile named `reviewer` with `":root"="write"`.
   - Effect: the fake still reports "read-only", and `test_task_run.py:385` still passes. Only `test_codex_compat.py` checks the filesystem string.
   - Fix: have the fake require `":root"="read"`.
8. [M] (diff) task_run.py:487
   - Input: Python 3.9.
   - Effect: `ignore_cleanup_errors` raises `TypeError` on every Codex dispatch.
   - Fix: drop it or guard it, if 3.9 is supported (no minimum found).

## Evidence
- Criterion 1: fails on finding 1. Otherwise `..` is refused, and file or dangling links resolve to their targets. No Write outside memory except finding 6. Filters are only `head`, `tail`, `grep`, `wc` (no `jq`, `tee`, `xargs`, `sed`, `awk`, `sh`, `>`).
- Criterion 2: met. `pr ready` is refused, `--wait` allowed, deny tests exist. `take --serve` and `resources --health` are refused, plain lease forms allowed.
- Criterion 3: met. The generated diff matches `build.py:80-85`. Claude `hooks.json` is unchanged. The unverified marker is in the code.
- Criterion 4: met. Own results are matched by session id after `realpath`, so `..` and outward links are refused.
- Criterion 5: argv is right for `task_run` and peer reviewers. The implementer's concern that peer reviewers get no scratch is wrong. Enforcement was not verified by me.
- Consequences 1: `Harness.run` callers include `peer.py:699` (finding 2).
- Consequences 2: `unblocked_work` returns non-zero on doubt, so the question is allowed.
- Consequences 3: newly reachable reads and memory writes (findings 1, 5, 6).
- Consequences 4: comment truncation (finding 4).
- Consequences 5: n/a: no new logging or persistence of refused input.
- Consequences 6: no test covers an operand before `-e` in the hook.
