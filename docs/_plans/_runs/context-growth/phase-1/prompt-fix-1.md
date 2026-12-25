# Fix round 1 — context-growth, phase 1

Address findings 1..6 in `docs/_plans/_runs/context-growth/phase-1/findings-1.md`; do not touch anything else.
The items in `followups.md` are not part of this round.

- For each finding add a failing test first, using the inputs in the findings list, and see it fail. Every listed
  input of items 3 and 4 needs an assertion that no value fragment is printed. A plain command after a simple
  preamble must still yield its command word.
- Items 3 and 4: the contract is "print the command word, never an argument or a value". A command whose word
  cannot be found safely is counted under the one label `(other)`. Do not add one regex branch per input; make
  unsafe forms fall to the label by construction.
- Items 5 and 6: the reviewer took the block shapes from format knowledge. Confirm them on a real transcript if
  one is at hand, noting key names and block types only; never copy transcript lines into a file.
- Scope fence: `plugins/agents-core/lib/context_profile.py`, `plugins/agents-core/lib/at.py`,
  `scripts/tests/test_context_profile.py`, `scripts/tests/run-all.sh`. Anything outside it: `NEEDS_CONTEXT`.
- Check: `python3 scripts/tests/test_context_profile.py`; `python3 scripts/build.py --check`.
- Append a `## Fix round 1` section to `docs/_plans/_runs/context-growth/phase-1/report.md`, one line per finding,
  with the check results.
- Plan rule A7: no downstream repository name, session id, session-specific path, transcript text or private tool
  name in any file.
- Do not commit or stage. Do not spawn subagents.
- Reply in at most 15 lines, ending with the `## Status:` block.
