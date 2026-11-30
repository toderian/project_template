# Phase 2 brief: briefs name the checkout; the driver refuses what it cannot do

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan:
docs/_plans/peer-implementer-and-code-repo.md. Read its "Why + scope", "Existing solutions" and
"### Phase 2" sections in full; they are the spec. Other phases are context only.

Phase 1 (committed) added `code_checkout(front, root) -> Path` to
`plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py`; reuse it, do not add a parser.

## This phase

Checklist:
- [ ] `render_brief(task, n, root)`: when `_runs/<ID>/state.md` exists and its frontmatter has
      `code_repo`, write a `## Code checkout` section just before `## Orchestrator notes`: the absolute
      checkout path (via `code_checkout`), the `branch:` value, and "Work only there; do not commit,
      switch branches or stash." No section when `code_repo` is unset or there is no state file.
      Use the existing frontmatter reading in task_brief.py if one exists; else the smallest one.
- [ ] `at task run` (`plugins/agents-core/lib/task_run.py`): in `preflight` (~line 1170), before
      `open_state` writes anything, when an existing `state.md` names a `code_repo` that resolves to a
      different repository than the hub, exit 2 with: "at task run does not support code_repo yet; run
      agents-core:execute-plan, with `implementer:` for a peer implementer". No harness starts and no
      `state.md` is created or changed. (If `preflight` runs before the state exists, the check only
      applies to a resumed run; that is enough: `init` with `--code-repo` happens before a driver run.)
- [ ] Tests: `scripts/tests/test_task_brief.py` — section present with code_repo (path + branch),
      absent without; `scripts/tests/test_task_run.py` — refusal exits 2, starts no harness
      (`--driver-cmd` stub not called / `--dry-run` style check as the file already does), state.md
      unchanged.

Shape: task_brief.py +15 lines max; task_run.py +10 max; tests +30 max.

## Orchestrator notes

- Work mode default-branch, autonomy L1.
- Scope fence: plugins/agents-tasks/skills/task-ledger/scripts/task_brief.py (render_brief + a tiny
  helper only), plugins/agents-core/lib/task_run.py (preflight only), scripts/tests/test_task_brief.py,
  scripts/tests/test_task_run.py.
- Repo rules: AGENTS.md at the repo root (python3 stdlib only).
- Use `plugins/agents-core/bin/at`, never the `at` on PATH.
- Run `python3 scripts/tests/test_task_brief.py` and `python3 scripts/tests/test_task_run.py`
  (name a command over 2 minutes and stop). Do not run run-all.sh.
- Do not commit, stage, stash or switch branches. Do not start agents.
