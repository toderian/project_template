## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:1 M:1)
1. [I] (diff) CHANGELOG.md:29 — the reply cap entry does not say it needs an agent id. The hook comments say Codex input is not probed and an id-less reply passes whole, so a Codex user with `at dispatch enable` may be promised short replies and get full ones. Add one clause, for example "Claude Code; a reply with no agent id, or one that cannot be saved, passes whole".
2. [M] (diff) CHANGELOG.md:19 — "survives a compaction whole" promises too much. The plan says re-attached skills share a 25,000-token total, most recent first, so a session with many later skills can still lose `agents-core:execute-plan`. "Fits the per-skill re-attach limit" is what was built.

## Evidence
Spec, phase 6 checklist:
- Five changes under `## Unreleased` (CHANGELOG.md:14-32), each saying what changes downstream. The two earlier entries are kept. Met.
- README.md:91 lists `at context` after the `at doctor` lines, with the comment in the same column. Met.

Claims against sources:
- `at context`: the flags match the parser in `plugins/agents-core/lib/at.py:2703-2710`. The printed sections, the 20,000 cut mark, the newest-transcript default and exit 3 match `plugins/agents-core/lib/context_profile.py:240-306`.
- `agents-core:execute-plan`: 35,119 matches the phase 2 report, and 16,969 matches the phase 2 (fix round 2) and phase 4 reports. I did not recount it. To confirm, run `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` in the phase worktree and expect 16969. The reminder wording matches `run-guard-remind.sh:19`.
- 18,000 limit: matches `scripts/tests/test_codex_compat.py:27`. The three skills named match the phase 3 report, and the entry states no size for them, so no recheck is owed after the phase 5 fix.
- Budget: 170000 matches `context_doctor.py:10`, and `guard_budget` lets `git config agents.contextBudget` win (lines 19-24).
- Reply cap: the 15-line and 1,500-character limits match `require-subagent-status.sh:37`. It applies to armed and dispatch-first sessions only (lines 59-66), and the second stop saves before passing (lines 90-102). The entry states the session limit, as required. Finding 1 rests on lines 28-30 and 114-119.
- All of phases 1 to 5 are present.

Form and rules:
- Entries follow the existing bold-name form. No version was edited and no dated heading was added.
- The added lines hold no other repository or project name, session id, quoted session text, or temporary or home path.
- Skill ids are in full `plugin:skill` form.

Quality and simplicity:
- The diff is +20 / -0 in two documentation files, with no flagged file, and matches the brief's estimate. It adds no code, state, fixture or test, and I have no simplicity finding.
- I ran no checks because my tools are read-only. `build.py --check` and `test_codex_compat.py` passes are the implementer's claim, and `run-all.sh` is deferred.

Consequences:
1. n/a: no signature, return value or error changed.
2. n/a: the diff relies on no helper.
3. n/a: no new code path.
4. n/a: documentation only, no invariant in code.
5. n/a: no failure path added.
6. n/a: no new check or test.

Report: docs/_plans/_runs/context-growth/phase-6/review.md