## Status: DONE
## Verdict: PASS
## Categories checked
A01, A02, A03 (no new dependencies), A05, A06, A08, A09, A10; LLM01, LLM05, LLM06; ASI01, ASI02, ASI05; secrets; weakened tests. A04 and A07 do not apply. Static review; nothing was executed.

## First-audit findings
G = `hooks/run-guard.sh`, C = `hooks/context-guard.sh`, O = `hooks/lib/run-open.sh`.

| # | State | Evidence |
|---|---|---|
| 1 | closed | `-I` at G:114,164,398,430,454, C:186, O:89. `lib` paths come from `BASH_SOURCE`, and `hooks.json` uses the plugin root. |
| 2 | closed | G:427 checks length, G:441 accepts only 0, 124 and 127; 125, 126 and 137 refuse. The fail-open takes any `owner-only:` text up to 300 characters. I found no item that forces 124 or 127. |
| 3 | closed | Owner check first (G:543), then the word allowlist (G:471). All six lines get no push offer. |
| 4 | partly | The original six inputs are refused; new bypasses in finding 1. |
| 5 | partly | Row changes restart the count (G:626); pre-seeding remains (finding 2). |
| 6 | open, accepted | `lib/grants.py:538` |
| 7 | open, accepted | O:52-59 |
| 8 | open, accepted | G:412 |
| 9 | closed | G:252,258 |
| 10 | closed in G:164 | `block-dangerous-git.sh:659` remains (finding 4). |

## Findings
1. **[M] Medium (diff) `hooks/context-guard.sh:41-131` — the scanner drops text that Bash executes.** Base scanned the raw command and refused these; each now passes strict mode:
   - `echo a\ #b; at task phase start X 3` (also `echo "a;"#b; …` and `echo ${x/ #/}; …`): line 69 reads `#` inside a word as a comment.
   - `cat <<EOF⏎$(⏎at task phase start X 3⏎)⏎EOF`: line 94 keeps only lines that contain `$(` or a backtick.
   - `cat <<E"O"F⏎EOF⏎at task phase start X 3⏎E` (also `<<EOF-1`): line 76 takes only part of the tag.
   - `echo $((1<<x))⏎at task phase start X 3⏎x`: the shift is read as a heredoc.
   - `echo "$(case x in x) at task phase start X 3;; esac)"`: the pattern's `)` closes the substitution.
   - `echo "${x:-"'"}"; at task phase start X 3; echo "'" # "`: nested quotes desynchronise the scanner.
   - `X='at task phase start X 3'; $X`, `$BASH -c '…'`, `env -S '…'`: not in `INTERPRETERS`.

   Effect: a phase starts past the context budget. It stays Medium because strict mode is opt-in, base already passed `at task "phase" start`, and nothing beyond the budget is exposed.

   Fix: invert the rule. Drop quoted text and heredoc bodies only for known-safe commands (`git commit -m`, `--line`, `cat` to a file) and scan everything else raw. Add these inputs to the deny table.

2. **[M] Low (diff) `hooks/run-guard.sh:627-635` — a pre-seeded count still buys a lasting pass.**
   - Input: `echo 6 > <guard dir>/<session>.count`. No key is needed, because an empty `GAVE_KEY` skips the reset.
   - Worst case: unlimited early stops while no row changes, with no refusal first. Without seeding, the same state costs five refusals.
   - The owner gets one GAVE_UP notice per arm (constant key, G:144-148), so later give-ups are silent.
   - It is Low because the same write access can delete the marker.
   - Fix: treat a count above 5 without a matching key as 1, and add `KEY` to the notice key.

3. **[M] Low (diff) `lib/sup_ask.py:485` — `cap_reached` reads a worker's `state.md` with no type or size check, under the profile lock.**
   - Input: `mkfifo state.md` in the worker checkout, then `at sup escalate` at `decide` or `full`.
   - Effect: the supervisor command hangs and holds the lock.
   - Fix: require `is_file()` and read at most 1 MiB, as `read_capped` does.

4. **[M] Medium (pre-existing) `hooks/block-dangerous-git.sh:659` — `python3 -` imports `shlex` from the session directory.** A planted `shlex.py` that exits 0 leaves `MERGE_HIT` unset. Fix: `-I`.

## Passes
- **Task 2:** `sup_ask.py:39` adds the absolute directory of `__file__`, never the cwd, both as a script and when `sup.py` imports it. `sup_event.py:21` does the same; `plan_receipt.py` imports only the stdlib.
- **`bin/at`:** runs `at.py` by absolute path, so the cwd is not imported.
- **Push command:** `shlex.quote` covers `$(…)`, backticks and `;`; `head -1` cuts newlines; stop text is never printed in it.
- **Scanner, safe cases:** `$'…'`, unterminated quotes, deep nesting and missing Python keep the whole text. `<<-`, two heredocs on one line, `\⏎`, `a#b`, `${x#y}`, CR and NUL are handled. It has no size or time bound, but I found no superlinear input.
- **Secrets:** none in the diff.

## Tests at risk
None. The fail-closed matcher test is restored.

## Summary
PASS: both High findings are closed, and the fix round adds no High or Critical weakness. Findings 1 to 4 are follow-ups.
