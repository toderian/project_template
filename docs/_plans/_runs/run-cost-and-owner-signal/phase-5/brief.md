# Phase 5 brief: schedule long jobs, share resources by lease

Spec: docs/_plans/run-cost-and-owner-signal.md §"Phase 5" (steps 1-2, Shape ≤ 14 added lines). Small docs-only phase, implemented by the orchestrator.
Scope fence: plugins/agents-core/skills/execute-plan/SKILL.md (step 5.9), plugins/agents-core/skills/unattended-run/SKILL.md, plugins/agents-core/seed/AGENTS.md.
Correction: `at lease run --ttl` is in minutes (lib/lease.py ttl*60), not seconds as the plan says.
BASE 90f42da.
