# Phase 4 brief: supervisor autonomy levels

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read in full: "Goal", "Constraints", "Decisions"
(D5, D7 especially), "### Phase 4". Phases 1-3 are done (4388457, 0e8d7d8, d787b56): read
plugins/agents-core/lib/grants.py (level lookup, `owner_only_match`), plugins/agents-core/lib/pr_merge.py
(`at pr merge|stack|status`, `Merge pending:` / `Stack:` lines). Phases 5-7 are context only.

## Checklist
Every step and every check under "### Phase 4" in the plan.

## Orchestrator notes
- Work mode default-branch on master; autonomy L1 (edit and test only; no commit).
- Scope fence: the files listed under Phase 4 in the plan (sup_tick.py, sup_ask.py, sup_guard.py,
  sup.py, sup_state.py, prepare-pack/SKILL.md, scripts/tests/test-at.sh), plus grants.py only for a
  small helper the tick needs (say why in the report).
- Default level is `strict` and must keep today's behaviour exactly; existing sup tests stay green.
- "Data or evidence loss" items: reuse the `data-loss:` reason/matching that grants.py and run-guard
  already use (run-guard default Owner only: line "code-repo merge (unless granted), release, deploy,
  anything that loses data or evidence"). No second vocabulary.
- A pending code PR never parks a task or blocks a dependent child: a child whose sibling's PR is
  pending is started stacked on that PR's branch (use `at pr stack`/the `Stack:` line from phase 2;
  read pr_merge.py for the interface).
- Grant lookups bounded and failing to `strict` on error.
- No downstream names. stdlib python3 only. Target about 300 changed lines.
- Run only the sup-related tests: `bash scripts/tests/test-at.sh` takes long; if it supports a
  filter use it, otherwise run it once at the end (it may take a few minutes; run it in the
  foreground with a generous timeout). Record real output.

## Orchestrator answer (NEEDS_CONTEXT, attempt 1)
- Scope fence extended: plugins/agents-core/lib/sup_workers.py and scripts/tests/test_sup_workers.py,
  for the child-stacking check only. Take the recommended option: in `_blockers`, a blocker whose
  worker row is `done` and whose run state.md has an unmerged `Merge pending:` PR no longer blocks;
  `worker_prompt` lists those PRs and tells the child to run `at pr stack <url> --branch <next>
  --task <child>` first. Do not change `at sup land` or the archive meaning.
- Concern 4 (the filter also binds the owner's chat supervisor at decide): keep it, but make the
  refusal text say the owner can still ask directly or set `autonomy strict`.
