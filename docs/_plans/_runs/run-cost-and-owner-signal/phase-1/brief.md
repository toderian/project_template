# Phase 1 brief: owner question notified while jobs run

## Context

Repo: agents-template (plugin marketplace: skills, hooks, the `at` CLI). Plan: docs/_plans/run-cost-and-owner-signal.md.
Read the plan's "Constraints" section and "### Phase 1" section in full; they are the spec. Other phases are context only.

## This phase

Checklist (from the plan, Phase 1 steps 1-4 and its Checks):
- [ ] run-guard.sh: a WAITING stop with a line `Needs you: <question>` above the `Run:` line calls the existing notify_owner with kind ASK and the question only as text; key cksum "ASK <question>" (same scheme as the BLOCKED key); stop kind and .status unchanged; nothing sent when SUP_HANDLED / supervised (follow how notify_owner already stays quiet under a supervisor).
- [ ] execute-plan SKILL.md + references/run-state.md + ask SKILL.md: open question asked once via agents-core:ask; later progress/status messages keep the `Needs you:` line until answered; a status reply starts with it.
- [ ] ask SKILL.md: permission classifier denial of an owner-authorised action: say the harness refused it, give the exact `! <command>` line, ask once.
- [ ] at.py doctor: WARN "owner notifications are off: set `git config agents.notifyCommand` or `AGENTS_NOTIFY_CMD`" when the repo has a docs/tasks_manager/_runs or docs/_plans/_runs directory and neither is set.
- [ ] Tests: test-hooks.sh (notify once with key ask-<cksum>; same question again sends nothing; a different question notifies; supervised sends nothing; .status kind=WAITING); test-at.sh (doctor warning present without notify, absent with one).

Shape: run-guard.sh +15 lines max, at.py +15 max, skills +12 lines total max.

## Orchestrator notes

- Work mode default-branch, autonomy L1. BASE 9de37a8.
- Scope fence: plugins/agents-core/hooks/run-guard.sh, plugins/agents-core/hooks/tests/test-hooks.sh, plugins/agents-core/lib/at.py (doctor only), scripts/tests/test-at.sh, plugins/agents-core/skills/execute-plan/SKILL.md, plugins/agents-core/skills/execute-plan/references/run-state.md, plugins/agents-core/skills/ask/SKILL.md.
- Existing BLOCKED/notify tests are at test-hooks.sh ~:868 and ~:986-992: mirror their setup (fake notify command); do not duplicate them.
- Skill prose: short, imperative, full plugin:skill ids; follow the existing style of each file.
- Decision lines in docs/_plans/_runs/run-cost-and-owner-signal/state.md apply (D1-D4).
- Do not run the whole suite; run test-hooks.sh and test-at.sh (each under ~2 min? if longer, name it and stop).
