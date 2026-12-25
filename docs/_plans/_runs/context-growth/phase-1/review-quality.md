## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 8 (C:1 I:5 M:2)
1. [C] (diff) plugins/agents-core/lib/context_profile.py:89-92 — a command that is only an assignment with `/` in the value (`KEY=abcd/EfGh123`) matches no preamble, `rsplit("/")` yields `EfGh123`, and `--detail` prints that secret fragment.
2. [I] (diff) plugins/agents-core/lib/context_profile.py:79 — `PW=correct\ horse cmd`: the value stops at the escaped space, so `horse` (part of the value) is printed as the command word.
3. [I] (diff) plugins/agents-core/lib/context_profile.py:79 — PASS=`echo hunter2 | base64` run (backtick substitution): the value ends at `` `echo ``, so `hunter2` is printed as the command word.
4. [I] (diff) plugins/agents-core/lib/context_profile.py:78 — `export PW="a;hunter2 x" && run`: the preamble cuts at the `;` inside the quotes, so `hunter2` is printed.
5. [I] (diff) plugins/agents-core/lib/context_profile.py:176 — a queued prompt with a pasted image has a list in `prompt`; `str()` counts the base64 as characters, so "prompts" takes nearly all growth of that interval.
6. [I] (diff) plugins/agents-core/lib/context_profile.py:185 — an image file attachment (`@shot.png`) goes through `len(json.dumps(item))` with its base64, so "attachments" swamps the real tool sources; it should weigh `IMAGE_CHARS`.
7. [M] (diff) scripts/tests/test_context_profile.py:520-526 — the test still passes with the `LEADING_TYPE` skip (module :125-127) deleted, because the junk line fails `json.loads` and is dropped by `except ValueError`. The "skipped before parsing" checklist item is unproven.
8. [M] (diff) plugins/agents-core/lib/context_profile.py:307-309 — the repo-root fallback for a run from a subdirectory has no test: the temp directory is not a git repo, so removing `top` passes all tests.

## Evidence
- Findings 1-4: traced `PREAMBLE` and `command_word` by hand, not executed. The brief's risk line forbids transcript text beyond tool, command and extension names. The test covers only `TOKEN='hush word'` followed by a command.
- Fix direction for 1-4: return `(other)` when the first word contains `=`, or when a consumed assignment or `export` value holds a backslash, backtick or unbalanced quote. Check: `command_word` on the four inputs above returns none of the fragments.
- Findings 5-6: the block shapes come from my knowledge of the transcript format, not from a sample here. The code paths are certain: `str(item.get("prompt"))` and `json.dumps(item)`. The worker can confirm the shapes on a real transcript, reporting key names and block types only.
- Finding 7 fix: make the skipped line valid JSON of an unwanted type that would change a result if parsed, or assert `json.loads` is not called on it.
- 25-line default: the worst case adds up to exactly 25 lines (3 header, 3 spread, 1 prompts, 10 sources, 8 skills), and `test_default_fits_25_lines` reaches it.
- Tests that do bite: the sidechain filter (900k call), the message-id dedup (second `m1` line) and the private-word assertions.
- Size: nothing flagged in size.md. All eight tests map to Test plan rows. Fixtures are generated inputs.
- Not verified: the module keeps the usage of the first line per message id, while `sup_digest._transcript_usage` keeps the last. If `output_tokens` differs between those lines, growth is overstated. Both comments say the usage is the same.
- Not run: the tests, and the `test-at.sh` failure the report lists (205-line migrated AGENTS.md), which I did not check against BASE.
- Consequences 1: no existing signature changed. `_context_of`, `counter` and `sup_workers.transcript` are only newly called.
- Consequences 2: `sup_workers.transcript` returns None for a malformed id or OSError, and `main` turns that into exit 3.
- Consequences 3: the new path only reads and writes to stdout. Its disclosure risk is findings 1-4.
- Consequences 4: skill, agent, MCP and extension labels print names only; command words are the one free-text path.
- Consequences 5: an unreadable file gives exit 3 with one stderr line, with no transcript text.
- Consequences 6: the failing input for each check is covered above; findings 7 and 8 are the checks that have none.

Report: docs/_plans/_runs/context-growth/phase-1/review-quality.md