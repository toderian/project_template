## Status: DONE
## Verdict: PASS
## Spec satisfied: yes for A1 to A5; A6 only partly checked; A7 not checked
## Findings
None. No `[C]`, `[I]` or `[M]` findings.
## Evidence
Criteria: 5 pass (A1 to A5), 0 fail, 1 partial (A6), 1 n/a (A7).
- A1 pass. On two real transcripts, compaction counts by trigger and re-attached skill sizes matched an independent count. The context after compaction matched on the one I compared (89k).
  - A fixture gave the expected owner prompts per segment (2, 1), 77k after compaction, and `CUT at 20,000` on the truncated skill.
  - Missing path, directory, unknown session, empty, invalid and binary input each exit 3 with one stderr line and no stdout.
  - Invalid lines mixed into a valid transcript are tolerated. `--session <uuid>` and `--detail` work.
- A2 pass. All `SKILL.md` files are under 18,000 characters (largest 17,856). `scripts/tests/test_codex_compat.py`, a `run-all.sh` step, fails on an 18,001-character skill in a throwaway copy and names it.
  - `build.py --check` alone does not catch an oversized skill; the criterion does not require it to.
- A3 pass. After `compact` and `resume`, the reminder says to load the skill only when its text is missing from context or ends with a truncation marker. The wording is the same whether the text is present, absent or cut.
- A4 pass. In an armed session, `at run-guard context` passes at 110,001, 150,000, 169,999 and 170,000, and is over budget from 170,001. An unarmed session is not refused.
  - The context-guard hook after a commit is silent at 110,001 and warns at 170,001.
  - A search found no remaining 110,000 or 110k under `plugins/`, `scripts/`, `README.md`, `AGENTS.md` or the top-level `docs/*.md`.
- A5 pass. Armed, `dispatch on` and checkout-default dispatch-first sessions were tried. The first over-cap stop saves the reply and asks for the short form ending `Saved:`. The second saves the new reply and passes.
  - This held for `general-purpose`, `Explore`, implementer and reviewer in armed and `dispatch on` sessions. The checkout default was tried with `general-purpose` only.
  - Plain sessions and `dispatch off` were not capped, and nothing was saved for the plain ones.
- A6 partial. `python3 scripts/build.py --check` prints `build: ok`. The full `run-all.sh` is n/a: the run rules forbid it.
  - `test_codex_compat.py` (15 tests), `test_context_profile.py` (11) and `test_skill_commands.py` (2) pass.
  - `test-hooks.sh` is incomplete: it hit my 290 s timeout with 81 PASS and 0 FAIL lines.
- A7 n/a: the search terms were not passed to me, and the rules forbid reading the diff.

Probes: 9 groups run, 0 failed.
- Invalid hook input and a missing transcript did not crash the reminder or the reply-cap hook.
- A path-like agent id wrote nothing outside the save directory. A 2 MB reply was handled.
- Six simultaneous stops for one agent kept all six replies.
- With an unwritable save directory, the reply passes whole with no message, as `subagent-protocol` documents for a failed save.

Limits of this run:
- The workspace boundary my role expects was not in place: I worked in the implementation checkout. I did not read the plan, run directory or diff content. Searches did show me a few single source and test lines naming the budget and size limits.
- No tests were added under `tests/spec_validation/`, because the code root was not to be changed. The probe scripts were temporary and are removed.
- The checkout changed during the run: `plugins/agents-core/hooks/tests/test-hooks.sh` gained 15 uncommitted lines (modified 06:16). I did not edit it. Another `test-hooks.sh` run from the same checkout was still active when I finished, and I left it alone. My hook-test result may predate that edit.