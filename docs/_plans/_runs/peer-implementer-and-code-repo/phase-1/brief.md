# Phase 1 brief: peer implementer follows `code_repo` and caps rounds

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan:
docs/_plans/peer-implementer-and-code-repo.md. Read its "Why + scope", "Existing solutions" and
"### Phase 1" sections in full; they are the spec. Other phases are context only.

The working tree already holds an uncommitted first version of `at peer run --role implementer`
(see `git diff`): `plugins/agents-core/lib/peer.py` (`implementer_peer`, `run_implementer`, exit 6 on
moved HEAD), its tests in `scripts/tests/test-at.sh` (block starting `# --role implementer:`), the
fixture `scripts/tests/fixtures/fake-peer.py` (`implement`, `implcommit` scenarios), and docs in
`plugins/agents-core/skills/subagent-protocol/references/peer-check.md` §"Peer implementer". Build on
it; do not rewrite what already works.

## This phase

Checklist:
- [ ] `task_brief.py`: extract the inline code_repo resolution at `check_state` (lines ~270-273) into
      `code_checkout(front: dict, root: Path) -> Path` (code_repo relative to `root` unless absolute;
      `root` when unset) and use it in `check_state`. Behaviour of `check_state` unchanged.
- [ ] `at.py` `cmd_peer`: pass the agents-tasks scripts dir (via `find_tasks_root()` /
      `tasks_root()`, `skills/task-ledger/scripts`) to `peer.main`, the way `task run` gets it.
      `peer.py` imports `task_brief` from there only for `--role implementer`.
- [ ] `peer.py` implementer: parse `--state` frontmatter; code checkout = `code_checkout(front, <git
      toplevel of the state file's directory>)`; run the harness with that checkout as repo (cwd and
      `codex exec -C`); HEAD-moved check on that checkout. Model/effort defaults still from
      `configured(<caller repo>)`.
- [ ] Refuse with exit 2 (message names the checkout, the branch seen and the fix: edit `branch:` in
      state.md): checkout not a git repo; detached HEAD; `branch:` missing or `unknown`; current
      branch ≠ `branch:`.
- [ ] `--phase N` required with `--role implementer` (exit 2 without it). Count dispatches in
      `<state dir>/phase-N/implementer-runs` (append one line per run whose reply status is not
      `NEEDS_CONTEXT` or `BLOCKED`). Before dispatch, with 4 counted runs already, refuse with exit 5
      (`CAPPED`) and the text "fix-loop cap reached: rule on the open findings (`Ruling:` lines), do
      not re-dispatch".
- [ ] Implementer prompt gets one line before the brief: `Code checkout: <abs path>, branch <b>. Work
      only there.`
- [ ] `execute-plan/SKILL.md` step 3 (the `at task run-state init` paragraph, ~line 170): one line —
      with `--code-repo`, `--branch` is the code checkout's branch.
- [ ] `peer-check.md` §"Peer implementer": add `--phase N`, the code checkout and branch refusal, and
      the cap in at most 5 changed lines; keep the section's style.
- [ ] Tests in `test-at.sh` (extend the existing implementer block; the fixture may need a scenario
      that replies `## Status: NEEDS_CONTEXT`): code_repo dispatch edits the code repo, not the hub;
      wrong branch refused; `branch: unknown` refused; missing `--phase` refused; 5th counted run
      refused with exit 5 and no CLI started; a NEEDS_CONTEXT reply is not counted. Update existing
      implementer tests for the new required flags. A unit test for `code_checkout` in
      `scripts/tests/test_task_brief.py`.

Shape: peer.py +60 lines max on top of the working tree; task_brief.py net ≤ +5; tests +60.

## Orchestrator notes

- Work mode default-branch, autonomy L1. BASE 629226f (working tree already dirty with the change above).
- Scope fence: plugins/agents-core/lib/peer.py, plugins/agents-core/lib/at.py (cmd_peer and the peer
  help line only), plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py (helper + check_state
  only), scripts/tests/test-at.sh, scripts/tests/fixtures/fake-peer.py, scripts/tests/test_task_brief.py,
  plugins/agents-core/skills/subagent-protocol/references/peer-check.md,
  plugins/agents-core/skills/execute-plan/SKILL.md (one line at step 3).
- Repo rules: AGENTS.md at the repo root (python3 stdlib only, skill naming by full plugin:skill id).
- Use `plugins/agents-core/bin/at`, never the `at` on PATH (it resolves to an old cache).
- Run `bash scripts/tests/test-at.sh` and `python3 -m pytest -q scripts/tests/test_task_brief.py`
  (or `python3 scripts/tests/test_task_brief.py` if pytest is absent). Do not run run-all.sh.
- Do not commit, stage, stash or switch branches. Do not start agents.
