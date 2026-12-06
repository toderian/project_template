Verdict: FAIL
Spec: 4 of 5 items met. Shape ceiling exceeded without justification.
Quality: pass with advisories.
Blocking: 1

## Findings: 3 (C:0 I:1 M:2)
1. [blocking] (diff) `plugins/agents-core/hooks/require-subagent-status.sh` — the plan's Shape line says "at most +40 lines". `size.md` shows +46 for this file. `phase-3/report.md` gives no reason for the overrun. The cause is `armed_run_dir()` (l.65-78), which re-parses the marker file with the same `task`/`state` loop as `armed_roots()` (l.44-60). Reuse that loop, or trim 6 lines, or record a justification.
2. [advisory] (diff) `require-subagent-status.sh:85-86` — over-cap replies from any agent type, Explore included, are written into `docs/.../_runs/<id>/replies/` in the tracked tree. They are untracked files that a later `git add docs/` would commit. This happens in normal armed runs, not only rare ones. Cheap fix: say in the protocol bullet or `.gitignore` that `replies/` is scratch. No code change needed.
3. [advisory] (diff) `require-subagent-status.sh:81` — an unarmed, already-continued subagent over the cap gets the CAP_WARN line on stderr. This happens because the ACTIVE check runs before the armed check. It is harmless (exit 0), but it breaks "passes untouched" by one stderr line.

## Evidence
- Item 1, "Done when" 1 (matcher `*`; status rule for roles; cap for any type in an armed session): met.
  - `hooks.json:46` and `hooks.codex.json` use `*`.
  - The script runs `cap_check` for non-role types (l.98-101) and after the status branch for roles (l.141).
  - `armed_run_dir` (l.68) returns nothing for an unarmed session, so `cap_check` returns at l.85.
- Item 1, "Done when" 2 (over cap: save, refuse once, ask for status/verdict/path; second long reply passes with a warning): met.
  - Save at l.86-89; refusal at l.91-93; marker at l.90.
  - Second stop: the marker check (l.35-39) passes with a warning.
  - `ACTIVE=true` also passes (l.81).
- Item 1, "Done when" 3 (cap on the short reply only; defined once in the protocol; cards point at it): met.
  - `subagent-protocol/SKILL.md:69-73` is the single definition.
  - `implementer.md` and `reviewer.md` only point at it.
  - The saved report is never truncated: `Report:` saves are byte-for-byte, and the cap saves a copy and never edits the original.
  - The hook comment (l.32) and the message text (l.91-92) restate "15 lines", which is acceptable.
- Item 1, "Done when" 4 (`briefs.md`: 15-line reply, pointers by path): met. The line was added at `briefs.md:7`.
- Item 3, loop and regression checks.
  - No loop: every refusal writes a marker or hits `ACTIVE`. If the save or marker fails, `cap_check` returns 0 and the subagent passes.
  - Cap thresholds (over 1500 characters or over 15 lines) are not aligned with the old 1200-character short-form trigger. A report-saved reply of 1201-1500 characters and up to 15 lines is refused by the old branch, then passes. No problem.
  - Newly matched types (Explore, general-purpose, third-party): the hook now runs `jq`, and a missing `jq` gives exit 2 for them too.
    - An unarmed session or an input without `agent_id` returns before any write.
    - The role path is unchanged apart from `cap_check`.
- Item 4, run directory and multiple armed runs.
  - "Last armed run wins" (l.75, the loop keeps the last existing state) is a rare case. Leave it.
  - Tracked-tree scratch (finding 2) is the real one, and it is advisory.
- Item 5, changed tests.
  - The symlink case now expects `exit=2`, and still asserts that `sr-out/long.md` is absent. It still proves the file is not written outside `docs/`.
  - The matcher check is weaker (compares `*` literally) but matches the new design.
  - The `test_sup_flow.py` filter `in ("*","implementer")` still selects the role hook.
  - New "cap" block covers: unlisted type, second pass, unarmed, short reply, role with status, `ACTIVE`, over 15 short lines.
  - Missing: no test for the no-`agent_id` case, which is Codex's path. This is minor.
- Item 6, P4 leakage: none. There is no coordinator budget and no PreToolUse Agent matcher in the diff.

## Status: DONE_WITH_CONCERNS
Report: docs/_plans/_runs/push-yes-and-context-followups/phase-3/review.md