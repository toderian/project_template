## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 5 (C:1 I:1 M:3)
1. [C] (diff) plugins/agents-core/lib/context_profile.py:178-181 — real transcripts write a second `invoked_skills` attachment with `"skills":[]` right after the full one; it overwrites the list, so the skills table and CUT mark vanish (A1, checklist item 1).
2. [I] (diff) scripts/tests/test_context_profile.py:165-170 — the test stays green with the `LEADING_TYPE` skip removed: the bad line raises `ValueError` and is dropped anyway, so "skipped before JSON parsing" is unproven.
3. [M] (diff) plugins/agents-core/lib/context_profile.py:78 — `export PW="x; hunter2 y"; ls` yields command word `hunter2`: argument text reaches `--detail` output.
4. [M] (diff) plugins/agents-core/lib/context_profile.py:301-302 — `projects_dir()` repeats the projects-root expression in `sup_workers.py:1133`.
5. [M] (adjacent) .github/workflows/check.yml:33-52 — CI lists tests one by one and does not run `test_context_profile.py`; the file is outside this phase's scope fence.

## Evidence
- Finding 1, code: each `invoked_skills` record assigns `skills = [... for s in item.get("skills") or []]`; only a compaction boundary resets it otherwise.
- Finding 1, real data: in one local transcript, all 5 compactions have a full `invoked_skills` line followed directly by one with `"skills":[],"skillsToReload":[...],"reloadTexts":[...]`. The first carries the truncation marker. The final list is therefore empty.
- Finding 1, why tests pass: the fixture has only one `invoked_skills` record per boundary.
- Finding 1, fix: extend the list (`skills += [...]`; the boundary already clears it). Add the empty second record to the fixture.
- Finding 1, check for the execution worker: run `python3 plugins/agents-core/lib/at.py context --transcript <transcript with a compaction and a cut skill>`. Today I expect no `skills re-attached` section (inferred from code and data, not run). After the fix the section shows the skill marked `CUT at 20,000`.
- Finding 2: `_records` catches `ValueError` around `json.loads`. A test that fails without the skip needs a valid-JSON skipped type that would change a number, or a spy on `json.loads`. The report's test-plan row "skipped record types not parsed" overstates the coverage.
- Finding 3: the `export` branch of `PREAMBLE` stops at the `;` inside the quotes, and the next word passes `SAFE_WORD`. This is a rare form; documenting the gap is enough.
- Module, stdlib only, main chain, compaction fields, per-segment numbers: met by reading `analyze()` against the assertions. The per-message `output_tokens` value is identical on every line of one message in a sampled transcript, so taking the first line is safe.
- Source attribution, command words, images, segment reset: met. Owner prompts: typed skill commands carry origin `human` and are counted; `/compact` carries none and is not.
- Reuse item: `_context_of`, `counter` and `sup_workers.transcript` are reused, and the report gives reasons for the rest. Met.
- CLI flags, newest transcript, exit 3: met. The default output is at most 25 lines by construction (3 + 3 + 1 + 10 + 8).
- 300 MB in seconds: the report's 2.4 s on 290 MB is not re-measured. Tests and `build.py --check` were not run by me.
- `at.py`: the change only adds a subcommand, and existing subcommands are untouched.
- Size: code net +299 against about 300 planned, test +174 against about 200. Nothing is flagged.
- A7: I saw no downstream name, session id or private tool name in the diff. I did not have the coordinator's term list.

Report: docs/_plans/_runs/context-growth/phase-1/review-spec.md