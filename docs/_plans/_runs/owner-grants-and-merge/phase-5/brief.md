# Phase 5 brief: supervised workers stop only for owner-only items

## Source
Plan: docs/_plans/owner-grants-and-merge.md. Read "Goal", "Decisions" (D5, D7), "### Phase 5".
Phases 3 and 4 are done (d787b56, 1fd8904): read plugins/agents-core/hooks/run-guard.sh (strict
check, `strict_scan`, `owner_only_stop`, DEFAULT_OWNER_ONLY, the `AGENTS_SUPERVISOR` skip),
plugins/agents-core/lib/grants.py (`level`), plugins/agents-core/lib/sup_ask.py (`owner_only_line`,
which follows Parent via `sup.unattended`).

## Checklist
Every step and check under "### Phase 5".

## Orchestrator notes
- Work mode default-branch on master; autonomy L1 (edit and test only; no commit).
- Scope fence: plugins/agents-core/hooks/run-guard.sh, plugins/agents-core/lib/sup_ask.py,
  plugins/agents-core/skills/unattended-run/SKILL.md ("Under a supervisor" paragraph),
  plugins/agents-core/hooks/tests/test-hooks.sh, scripts/tests/test-at.sh or
  scripts/tests/test_sup_ask.py if sup_ask changes. `at.py` only for a tiny read command if the
  hook needs the level and `at grant show` output is not enough (say why).
- Under `AGENTS_SUPERVISOR`, strict means the task's level is `decide` or `full` (from the grant
  store, bounded `timeout 5`, failing open to today's behaviour). At `strict`/unknown level:
  today's behaviour exactly (merge send-back from phase 3 still applies in every run).
- At `full`, Owner only: items are decided by the tick (D5), so a supervised worker at `full`
  is let through only for a data-loss item; say so in the send-back text. At `decide` an
  `owner-only:` item matched against the task's Owner only: line (or default) is let through.
- Send-back text: "ask the supervisor with `at sup ask`, it decides at level <level>".
- Known gap from phase 4 (Ruling): run-guard's `Owner only:` read does not follow Parent while
  sup_ask does. Close it here if cheap (reuse the same rule: follow `| Parent |` up to 3 levels),
  so the hook and the tick agree.
- No downstream names. Bash/jq/stdlib python3. Target about 120 changed lines.
- Run test-hooks.sh (about 2 min) and any sup test you touch.
