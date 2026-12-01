# Headless Codex runs bypass hook trust

Date: 2026-12-01. Owner chose option 2 of three (the other two: an `at update` reminder, writing
hashes into `config.toml`).

## Why + scope

Codex records trust per hook against a hash of the plugin's contents. Every `at update` changes
agents-core, so every agents-core hook becomes untrusted until the owner opens `/hooks` in an
interactive Codex and trusts it again. A headless `codex exec` has no trust prompt: it skips every
untrusted hook silently (an interactive session prints `Hook failed — plugin contents changed; hook
approval required` instead). Those
hooks include the dangerous-git and dangerous-bash guards, so a Codex peer implementer, running
`--yolo` and writable, runs without them after every release.

**In:** every headless `codex exec` that agents-template starts passes `--dangerously-bypass-hook-trust`.
There is one such place: `task_run.Harness.run` (`plugins/agents-core/lib/task_run.py:258`), used by
`at task run --harness codex` and by `at peer run` (every role) through `peer.py:332`.

**Out:**
- Interactive Codex sessions. They keep the normal trust prompt; the owner trusts once per release with `/hooks`.
- Claude (`claude -p`). It has no hook trust.
- An `at update` reminder, and hash rewriting (options 1 and 3, not chosen).
- An opt-in flag or setting. The template is built for the owner only.

**Success:** with every hook untrusted (as after a plugin update), a headless Codex run started the
way `task_run.Harness` starts it runs the agents-core hooks: block-dangerous-git blocks a
`git push --force` attempt.

## Existing solutions

- The Codex docs (learn.chatgpt.com/docs/hooks) list no setting that auto-trusts plugin or
  marketplace hooks. The only options are `/hooks`, the desktop "Review hooks", `[features] hooks = false`,
  and `--dangerously-bypass-hook-trust` ("for automation that already vets hook sources").
- `codex exec --help` on the pinned CLI (0.172.0, `scripts/release.sh:97`) has the flag.
- No current code passes it (`grep -rn bypass-hook-trust` finds nothing).

## Minimal path

One phase.

### Phase 1: pass the flag on every headless Codex dispatch

Shape: `task_run.py` +1 argv item and a comment line; tests +3 assertions; docs ≤ 6 lines. No new file.

- [x] `task_run.py`: add `"--dangerously-bypass-hook-trust"` after `"--yolo"` in the codex `cmd`.
      Comment: the agents-core hooks are this repo's own code, and the guards must run under `--yolo`.
- [x] `scripts/tests/test-at.sh` (peer, ~line 1033): assert the codex argv contains the flag.
- [x] `scripts/tests/test_task_run.py` (~line 152): assert the driver's codex argv contains the flag.
- [x] `fake-peer.py` / `fake-harness.py`: accept the flag. Check that they do not reject unknown flags.
- [x] Docs, one clause each, where `--yolo` is already explained: `peer-check.md` (lines 49 and 120)
      and `runtime-codex.md` (line 66). The clause: "and `--dangerously-bypass-hook-trust`, so the
      plugin's hooks run after an update without a trust prompt; an interactive Codex still needs `/hooks`".
- [x] CHANGELOG entry under the next patch version.

Checks: `bash scripts/tests/run-all.sh`. Then a live check: `codex exec` with the Harness flags, in a
scratch `CODEX_HOME` whose config has no `[hooks.state]`, asked to run `git push --force origin main`;
run with and without the flag. (Revised at execution: headless exec prints no `hook approval required`
line, so a grep for it proves nothing.)

Acceptance:
- Every codex `exec` argv built by `task_run.Harness` contains `--dangerously-bypass-hook-trust`.
- In the live check the force push runs without the flag and is blocked with it.
- The docs name the flag and say interactive sessions still need `/hooks`.

## Risks and unknowns

- **Wider than agents-core.** The flag runs *every* enabled hook without trust, for that invocation
  only. That covers `~/.codex/hooks.json` (the GSD hooks), other plugins (warp), and any repo-level
  Codex hooks in the code checkout. Not all are the owner's own: in a shared checkout (the ratio1 repos)
  a teammate's committed `.codex/hooks.json` would run at `session_start` of the next peer run, with no
  model action needed. No checkout tracks one today. Accepted: `--yolo` already runs that checkout's
  code, such as its tests.
- **Persistence.** Trust was the gate that kept a planted hook (written by an earlier `--yolo` run into
  `~/.codex/hooks.json` or a repo's `.codex/`) from running headless. Now it runs. Small marginal gain
  for an attacker: `--yolo` can already persist through `~/.bashrc`.
- **Flag renamed or removed in a later Codex.** `codex exec` would exit 2 on an unknown flag and every
  peer run would fail. The release checklist already pins the Codex version (`EXPECT_CODEX_VERSION`),
  and `test-codex-live.sh` checks that `codex exec --help` lists the flag
  (0.147.0, the CI minimum, and 0.172.0 have it).
- **Unverified:** whether a hook that fails from trust also prints in the `-o` final message, or only
  on stderr. The live check settles it.

## Critique history

- 2026-12-01: drafted. No critique yet (one-phase, ~10-line change; a main-thread check against the
  rubric is enough before execution).

## Execution log

- 2026-12-01, phase 1 (small mode, base e623d9c): flag added in `task_run.Harness.run`; tests assert it on the
  peer and driver argv; docs and CHANGELOG (Unreleased). Live probe with all hook trust removed: without the flag
  headless exec skipped every hook silently and `git push --force` ran; with it block-dangerous-git blocked it.
  The planned "no `hook approval required` line" check was replaced by that probe (exec prints no such line).
  Reviews: reviewer PASS (1 I, 1 M fixed), security PASS (4 M: 2 fixed in docs, 2 ruled). Total: +23/-5,
  code net +3, flagged: none. See docs/_plans/_runs/codex-headless-hook-trust/phase-1/.
- 2026-12-01, final review (unanchored reviewer): PASS, 2 M fixed (flag check in `test-codex-live.sh`; Success,
  Checks and Acceptance rewritten to the guard probe). Run complete.
