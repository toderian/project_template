# Plan: peer implementer and `code_repo` hardening

Created 2026-11-30. Source: the RedMesh phish-ops session (`8047fc5b`, PO-004, PO-006, RM-288).
Builds on the uncommitted `at peer run --role implementer` change in the working tree.

## Why + scope

The owner wants to say "let Codex implement, you supervise" (or the reverse) and get a run in which
the other CLI writes the code, this session reviews natively and commits. The RedMesh session showed
five template defects on that path:

1. **`code_repo:` is ignored by the scripted driver and the brief.** `at task run PO-004 --harness codex`
   ran the implementer with cwd = the hub, so Codex found and edited the owner's main PhishOps checkout
   on the wrong branch; `diff.patch` was built in the hub and the reviewers got a 2-line patch for
   three failed rounds. `task_run.py` never reads `code_repo`; `task_brief.render_brief` never names
   the checkout. The orchestrator pasted `Code checkout: … Work only there` into every brief by hand.
2. **The new peer implementer has the same gap.** `at peer run --role implementer` runs in the cwd's
   repo and ignores `code_repo:` in `--state`; nothing checks the branch.
3. **Installed plugins silently lag the marketplace.** The Claude cache stopped at 1.14.0 (user) and
   1.7.0 (redmesh project) while the template is 1.19.5. `~/.local/bin/at` resolves to the newest
   cache (1.14.0) while hooks run from the live directory marketplace, so a session mixes versions;
   the seed routed to `agents-tasks:supervise`, which 1.14.0 lacks (`Unknown skill`). Nothing at
   session start says so.
4. **The fix-loop cap is not enforced outside the driver.** PO-004 phase 2 ran `findings-1..5`, cap 3,
   because rounds 4–5 were hand-run `codex exec` calls.
5. **Hand-rolled `codex exec`.** Eleven calls piped a version-pinned cache card
   (`…/agents-core/1.14.0/agents/implementer.md`) into `codex exec`.

**In:** `peer.py` (code checkout, branch check, round cap), `task_brief.py` (code checkout line),
`task_run.py` (refuse `code_repo` it cannot honour), `at.py` (cache-behind-marketplace line in
`doctor --drift` and `doctor`), skill text for the rule in 5, tests, CHANGELOG, one release.

**Out:**
- Full `code_repo` support inside `at task run` (split staging, diff, size and commits across two
  repos). Deferred; the driver refuses instead (see Minimal path, phase 2).
- A hook that blocks `codex exec` in Bash. Doc rule only; revisit if it recurs after this release.
- Auto-running `at update`. The line names the command; the owner runs it.
- RedMesh fixes: `.local/repos.map` entry for `redmesh-phishops`, `.gitignore` for
  `_devctl/edge_nodes_volumes/` (the `keystore` warnings). Done downstream after the release.
- Changes to the read-only review peer (owner decision: leave as is).

**Success criteria:**
- A peer implementer dispatched from the hub with `code_repo:` in `state.md` edits only the code
  checkout, and refuses when that checkout is on another branch than `branch:`.
- Every brief `at task brief` writes for a run with `code_repo:` names the absolute checkout and branch.
- `at task run` on a run with a `code_repo` other than the hub exits 2 with a message naming the
  supported path, before any dispatch.
- A fifth implementer dispatch for one phase (first run + three fix rounds) is refused with exit 5.
- A session start in a repo whose installed agents-core is older than the marketplace manifest prints
  one line naming both versions and `at update`.
- `bash scripts/tests/run-all.sh` passes.

## Scope check

Estimate: 6 code/test files + 4 doc files + CHANGELOG = 11. Halt and re-scope above 16.

| File | Change |
|---|---|
| `plugins/agents-core/lib/peer.py` | code checkout + branch check + round cap |
| `plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py` | `## Code checkout` in `render_brief` |
| `plugins/agents-core/lib/task_run.py` | refuse foreign `code_repo` |
| `plugins/agents-core/lib/at.py` | cache-behind line |
| `scripts/tests/test-at.sh`, `scripts/tests/fixtures/fake-peer.py` | peer + drift tests |
| `scripts/tests/test_task_brief.py`, `scripts/tests/test_task_run.py` | brief + refusal tests |
| `subagent-protocol/references/peer-check.md`, `execute-plan/SKILL.md`, `execute-plan/references/runtime-codex.md`, `execute-plan/references/run-state.md` | rules |
| `CHANGELOG.md` | entry |

## Existing solutions

Searched the repo:
- `task_brief.check_state` resolves `code_repo` (relative to the hub) in three inline lines and verifies
  commits there (`task_brief.py:270-298`). Extract them as `code_checkout(front, root) -> Path` and use
  it in `check_state`, `render_brief`, `task_run` and `peer.py`; no second parser.
- `task_run.Runner.must_not_have_committed` is the HEAD-moved check; `peer.py` already mirrors it
  (exit 6). Keep.
- `peer.gate_runs` is a per-branch run counter for the review push gate. The round cap reuses its
  shape (a small count file), keyed by run and phase instead of branch.
- `at.py` already has `cached_plugins_for_harness`, `_version_key`, `drift_items` and the session
  hook `hooks/session-drift.sh` → `at doctor --drift`. The new line joins that output; no new hook.
- `~/.claude/plugins/known_marketplaces.json` records the directory marketplace's `installLocation`;
  its `plugins/agents-core/.claude-plugin/plugin.json` holds the marketplace version.
- Lane runners (`task_lanes.py`) separate a worktree from the integration checkout, but inside one
  repository; they do not cover a second repository, so they are not a base for `code_repo` in the
  driver.

Outside: nothing relevant; this is internal plumbing.

## Minimal path

### Phase 1 — peer implementer follows `code_repo` and caps rounds

Shape: `peer.py` +60 lines at most; tests +40.

- `at.py` passes the agents-tasks scripts path to `peer.main` as it does for `task_run`
  (`task_run.py:492`); `peer.py` imports `task_brief` and calls `code_checkout` on the `--state`
  frontmatter (else the cwd repo). Run the harness there. Model and effort defaults still come from
  `agents.peers` in the caller's checkout (the hub), not the code checkout.
- Refuse (exit 2) when the checkout is not a git repo, HEAD is detached, `branch:` is missing or
  `unknown` (`run-state init` default, `task_brief.py:382`), or the checkout's current branch differs
  from `branch:`. Each message names the branch seen, the checkout, and the fix (edit `branch:` in
  `state.md`).
- `execute-plan/SKILL.md:170`: one line — with `--code-repo`, `--branch` is the code checkout's branch.
- `--phase N` required with `--role implementer`. Count dispatches in
  `<state dir>/phase-N/implementer-runs` (one line per run that returned a status other than
  `NEEDS_CONTEXT`/`BLOCKED`). Refuse a fifth with exit 5 and the text "fix-loop cap reached: rule on
  the open findings (`Ruling:` lines), do not re-dispatch".
- The implementer prompt gets one line: `Code checkout: <abs path>, branch <b>. Work only there.`
- Tests: code_repo dispatch edits the code repo not the hub; wrong branch refused; cap at 5th run;
  NEEDS_CONTEXT does not count.

### Phase 2 — briefs name the checkout; the driver refuses what it cannot do

Shape: `task_brief.py` +15; `task_run.py` +10; tests +30.

- `render_brief(task, n, root)` gains the state's `code_repo` and `branch` (read from
  `_runs/<ID>/state.md` when it exists) and writes a `## Code checkout` section before
  `## Orchestrator notes`: absolute path, branch, "work only there; do not commit, switch branches
  or stash".
- `at task run`: in `preflight` (`task_run.py:1170`), before `open_state` writes anything, when
  `code_repo` resolves to a different repository than the hub, exit 2: "at task run does not support code_repo yet; run
  agents-core:execute-plan, with `implementer:` for a peer implementer".
- Tests: brief contains the section only when `code_repo` is set; driver refusal starts no harness
  and creates no `state.md`.

### Phase 3 — stale plugin cache shows at session start

Shape: `at.py` +35; tests +20.

- `installed_behind()`: for the `agents-template` entry in `known_marketplaces.json`, read the
  marketplace's `plugins/agents-core/.claude-plugin/plugin.json` version; compare with the newest
  `~/.claude/plugins/cache/agents-template/agents-core/<v>`. Return a line when the cache is older.
  Codex: same with its cache, only when present. (The hook runs the marketplace's own `bin/at`, so a
  running-`at` comparison adds nothing there.)
- `at doctor --drift` prints it (file reads only, stays cheap); `at doctor` reports it as WARN.
- Tests: fake HOME with cache 1.14.0 and marketplace 1.19.5 → one line naming both and `at update`;
  equal versions → nothing.

### Phase 4 — rules and release

Shape: docs only, net under +25 lines.

- `peer-check.md` §"Peer implementer": `--phase`, code checkout, branch check, cap; "never call
  `codex exec` or `claude -p` directly for a role: go through `at peer run`".
- `runtime-codex.md` and `execute-plan/SKILL.md` step 4: same rule in one line each; at
  `runtime-codex.md:64` add "`at task run` refuses a `code_repo` run".
- `run-state.md`: note `implementer-runs` file.
- CHANGELOG, `scripts/release.sh <next>`. Then, on the owner's word: push, `at update` in this
  machine, and the RedMesh follow-ups.

## Risks and unknowns

- `known_marketplaces.json` and the cache layout are Claude Code internals; the check must fail
  silent (no line) on any parse or path error, never break session start.
- Hooks run from the live directory marketplace while `at` runs from the cache: phase 3 detects the
  skew but does not remove it. Whether Claude Code should load hooks from the cache too is outside
  this plan.
- Counting rounds by file can be reset by deleting the file. Accepted: it guards against drift, not
  a hostile orchestrator.
- `branch:` may hold the hub's branch while `code_repo` is on another, in old and new runs alike
  (`execute-plan` runs `init` in the hub). The refusal names what it saw; the SKILL line fixes new runs.
- The cap counts only `at peer run` dispatches; native or hand-run ones rely on the doc rule.

## Critique history

- Round 1, plan-critic (2026-11-30): PROCEED, composite 3.4. Six fixes folded in: shared
  `code_checkout` helper instead of a copy; refuse missing/`unknown` branch and document `--branch`
  with `--code-repo`; driver refusal in `preflight` before `state.md` is written; drop the running-`at`
  version comparison; correct the `runtime-codex.md` edit; name the hub as the source of model/effort.

## Execution log

- 2026-11-30 Phase 1: peer implementer runs in the `code_repo` checkout on `branch:`, needs `--phase`,
  caps at four counted runs (failed/timed-out runs count), one `state_front` parser, shared
  `code_checkout` helper. Reviews: spec PASS, quality PASS, security PASS (1 I fixed), re-review PASS.
  See docs/_plans/_runs/peer-implementer-and-code-repo/phase-1/.
- 2026-11-30: phases 2–4 committed (5b27fa1, 685eb5f, 01923fd), release 1.20.0 tagged (f3c4ba1). Final review PASS; two minor gaps parked as `Ruling:` lines in the run state (fresh `at task run` without `code_repo` in state; hub HEAD unchecked when `code_repo` is set). Push awaits the owner.
