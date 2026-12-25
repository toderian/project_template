## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)

Report: docs/_plans/_runs/context-growth/phase-1/re-review-1.md

## Evidence
All six findings are fixed. I traced them statically against `fix-1.patch`. I ran no tests, and the three permitted inputs hold no test log. Line numbers are post-fix, taken from the patch hunks.

1. **Fixed.** `context_profile.py:154` replaces the skills list only when `item.get("skills")` is non-empty, so a later `[]` record no longer overwrites it. The test at `test_context_profile.py:166-173` covers both the kept list and the clearing by a later boundary. The boundary-clearing code is outside the patch, so that half rests on the test.
2. **Fixed.** The skipped line is now valid JSON with type `api-request-blob`, and the test asserts `json.loads.call_count == 3` (`test_context_profile.py:204-208`). Without the `LEADING_TYPE` skip, that line would be parsed and the count would be 4.
3. **Fixed.** `KEY=abcd/EfGh123` is read as one assignment word, `command_word` skips it, and the result is `(other)`.
4. **Fixed.** I traced all eight inputs through `SHELL`, `ENDS_WORD` and `command_word` (`context_profile.py:14-69`), in the finding's order:
   - The first two return `(other)`, the third `run` and the fourth `ls`.
   - The last four (`$(` heredoc, escaped quote, escaped space, backtick) return `(other)`.
   - `P=(...)`, `$'...'`, `${X:-...}` and an unclosed quote also return `(other)`.
   - I found no input that prints part of a value.
5. **Fixed.** `arrived` (`context_profile.py:126-137`) takes text from the text blocks and adds `IMAGE_CHARS` per image block. Both the `queued_command` and user-record callers pass content through it, so base64 is no longer counted as characters. The test expects 10,000 for 1,000 text characters plus one image.
6. **Fixed.** `context_profile.py:159-160` weighs a `file` attachment whose `content.type` is `image` as `IMAGE_CHARS`, ahead of the `json.dumps` fallback. The test at `test_context_profile.py:154-164` covers it.

**Limit of the new reader (not a finding).** It returns `(other)` more often than the old pattern. Examples are `cd "$DIR" && git status` and `cd x 2>/dev/null; ls`. The fix-round contract allows this and no value is exposed, but the `(other)` row in the command table may grow.

**For the execution worker, if no run is already recorded.** Run `python3 scripts/tests/test_context_profile.py`. Expect exit 0 and `OK`.