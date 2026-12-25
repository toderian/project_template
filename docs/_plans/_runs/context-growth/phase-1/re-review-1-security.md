## Status: DONE
## Verdict: PASS
## Categories checked: A05 input parsing, A09/LLM02 sensitive data in output, A10 failure path, secrets in the diff
## Findings:
1. [M] (diff) plugins/agents-core/lib/context_profile.py:32 — a lone carriage return counts as a blank, so `KEY=abc\rhunter2` (`\r` is a real CR) prints `hunter2`
2. [M] (diff) plugins/agents-core/lib/context_profile.py:28,70 — `claude` and `codex` also take a free-text prompt, so `claude fix the login` prints `claude fix`, the first word of an argument
## Tests at risk: none; the patch adds `test_no_value_is_printed_as_the_command_word`
## Summary: items 3 and 4 are fixed; two low-impact gaps in the "never an argument or a value" rule remain.
Report: docs/_plans/_runs/context-growth/phase-1/re-review-1-security.md

## Detail
Evidence is a hand trace of the current source. I have no shell, so I ran nothing.

**Item 3: fixed.** `KEY=abcd/EfGh123` is skipped as an assignment (line 55), no words are left, and the result is `(other)`.

**Item 4: fixed for all eight inputs.**
- `export KEY="x\nMIIabc/def+gh\ny"` and `export P="a;hunter2 b"`: the quoted value is one word and is consumed. Result: `(other)`.
- `export PW="a;hunter2 x" && run` gives `run`; `export PW="x; hunter2 y"; ls` gives `ls`.
- `MSG=$(cat <<'EOF'...`, `P="a\"b hunter2 x" ls`, `PW=correct\ horse cmd` and ``PASS=`echo ...` run``: the word breaks at `$(`, the quote, the backslash or the backtick. `ENDS_WORD` then ends the reading. Result: `(other)`.

**Further forms traced, no value printed:**
- Values: `${X:-a b}`, `$[1 + x]`, `$((..))`, `$'..'`, `$".."`, `"$HOME/x y"`, `'it'\''s x'`, open quotes.
- Arrays: `A=(..)`, `A+=(..)`, `A[0]=x/y`.
- Operators: `|`, `||`, `&`, redirects, heredocs, `<(..)`, subshells, line continuations.
- Other: `#` inside a word, comments holding quotes or `;`, `cd`/`set`/`source` with quoted separators, no-break space, a non-string `command`.

**Finding 1.** Bash does not split words on CR, so the text after it is still part of the value. CRLF line ends are safe. Medium because a lone CR inside an unquoted value is very unlikely. Fix: accept `\r` only before `\n`, for example `[ \t]+|\r(?=\n)`.

**Finding 2.** Only an unquoted first word of up to 21 lowercase letters or hyphens can appear; quoted prompts print `claude` alone. Medium because the leak is one short word. Fix: for these two programs, print the second word only if it is in a fixed list of known subcommands.

**Failure path.** Unreadable text ends in the fixed label, and the error at line 303 prints no transcript content. The patch adds no real secret; the test values are dummies.

**Check for the execution worker**, from the repository root:
```
PYTHONPATH=plugins/agents-core/lib python3 -c 'import context_profile as c; print([c.command_word(s) for s in ("KEY=abcd/EfGh123", "KEY=abc\rhunter2", "claude fix the login")])'
```
Expected now: `['(other)', 'hunter2', 'claude fix']`. After both fixes: `['(other)', '(other)', 'claude']`.