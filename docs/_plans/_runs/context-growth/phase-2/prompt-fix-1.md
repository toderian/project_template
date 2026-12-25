# Fix round 1 — context-growth, phase 2

## Direction of the round (ruling of the coordinator)

- An entry in `SKILL.md` may leave detail out, but it must be true when read alone. It never states a rule more
  broadly than the old text did: a condition on when something runs or on who decides (the peer only where the
  policy requires it; final repair only for a failed check, a critical finding of diff origin or an unmet
  criterion; a `Ruling:` only at the cap and never for a finding whose acceptance loses data or evidence, a
  remaining required failure or the structural-round rule) stays in the entry itself.
- Every limit on what the coordinator may decide without the owner, and every rule about how a turn may end, is in
  `SKILL.md` itself, not only in a reference. A coordinator after a compaction has `SKILL.md` and nothing else.
- `SKILL.md` says which references to read again after a compaction, and that list includes
  `references/run-to-end.md` if any rule still lives only there.
- No rule is stated in full in two places: where `SKILL.md` and a reference both need it, `SKILL.md` holds the rule
  and the reference holds the detail.
- Budget: `SKILL.md` stays at or under 16,500 characters (`wc -m`) and 500 lines; it is at 12,164 now, so the
  limits above fit. Step numbers 0 to 8 and sub-steps 5.1 to 5.12 do not change.

## Task

Address findings 1..12 in `docs/_plans/_runs/context-growth/phase-2/findings-1.md`; do not touch anything else.
The items in `followups.md` are not part of this round. Work in the phase 2 worktree, on your uncommitted tree.

- Old text is `git show 382ae54:plugins/agents-core/skills/execute-plan/SKILL.md`; take conditions and limits from it.
- Item 10: the new cases must fail on the old reminder line, and one case must reject "Load agents-core:execute-plan".
  Show this by comparing strings; do not run `test-hooks.sh`.
- The hook is live: `plugins/agents-core/hooks/run-guard-remind.sh` must pass `bash -n` at every save, stays
  harness-neutral and keeps the literal `agents-core:execute-plan`.
- Scope fence: `plugins/agents-core/skills/execute-plan/SKILL.md`,
  `plugins/agents-core/skills/execute-plan/references/`, `plugins/agents-core/hooks/run-guard-remind.sh`,
  `plugins/agents-core/hooks/tests/test-hooks.sh`. Anything outside it: `NEEDS_CONTEXT`.
- Checks: `wc -m plugins/agents-core/skills/execute-plan/SKILL.md`; `python3 scripts/tests/test_codex_compat.py`;
  `python3 scripts/build.py --check`; `bash -n` on edited hooks. `test-hooks.sh` and `run-all.sh` stay deferred.
- Append a `## Fix round 1` section to `docs/_plans/_runs/context-growth/phase-2/report.md`: for each finding what
  changed and where, or why it was not changed, then the check results. Repo-relative paths only.
- Plan rule A7: no downstream repository name, session id, session-specific path, transcript text or private tool
  name in any file.
- Do not commit or stage. Do not spawn subagents.
- Reply in at most 15 lines, ending with the `## Status:` block.
