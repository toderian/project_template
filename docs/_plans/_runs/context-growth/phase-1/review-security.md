## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked: A01, A02, A03, A05 (injection, ReDoS), A08, A09 (output disclosure), A10, LLM02, LLM05, LLM10; A04, A06 and A07 have no surface here
## Findings:
1. [I] (diff) plugins/agents-core/lib/context_profile.py:30 — [High, A09/LLM02] `PREAMBLE` cuts inside quoted or nested shell values, so `--detail` can print an argument or secret fragment as a "command word"
2. [M] (diff) plugins/agents-core/lib/context_profile.py:58 — [Medium, LLM05/A09] skill, agent type, tool, MCP server, re-attached skill (:132) and trigger (:121) names are printed without an allowlist
3. [M] (diff) plugins/agents-core/lib/context_profile.py:32 — [Low, A05/LLM10] exponential regex backtracking on `A=$(a)$(a)...`
4. [M] (pre-existing) .gitignore:8 — [Low, A02] `.creds/` is ignored; `.env` and `credentials.*` are not
## Tests at risk: none deleted or weakened. `scripts/tests/test_context_profile.py` covers only a simple quoted assignment, so it misses finding 1.
## Summary: file access is sound, but `--detail` breaks the "never its arguments" contract for multi-line, nested or escaped values.
Report: docs/_plans/_runs/context-growth/phase-1/review-security.md

## Detail
I traced findings 1 and 3 by reading the code. I did not run them.

**1. Fragment leak.** `SAFE_WORD` limits the shape of the word, not its origin. The result is one fragment of up to 40 characters per command. These inputs leak:
- `export KEY="x\nMIIabc/def+gh\ny"` (real newlines): the `export` branch stops at the first newline, and `rsplit("/")` then yields `def+gh`. Key material can surface this way.
- `export P="a;hunter2 b"`: the branch stops at the quoted `;` and yields `hunter2`. `cd` and `set` share the branch.
- `MSG=$(cat <<'EOF'\nfix (see a) hunter2 more\nEOF\n) git log`: `\$\([^)]*\)` ends at the first `)` and yields `hunter2`. Heredoc message bodies with parentheses are ordinary agent commands.
- `P="a\"b hunter2 x" ls`: the escaped quote is not understood and yields `hunter2`.

Attack vector: the owner pastes `--detail` output into this public repository, or an agent reads it into its context. That also breaks plan rule A7.

Fix: skip preambles with a quote-aware scan. Return `(other)` when a value has an unbalanced quote, a backslash escape, a newline inside quotes, or a nested or multi-line `$(`. Add the four cases as tests.

**2. Unchecked labels.** `skill` and `subagent_type` are model-written tool inputs. A malformed call can put free text, newlines or ANSI escapes on the terminal, or instructions in front of an agent that reads the output. A newline also breaks the 25-line limit. Fix: pass every label through one allowlist, such as `[A-Za-z0-9_.:+-]{1,80}`, else `(other)`. Real MCP server and skill names still print by design, so check output against A7 before committing it.

**3. ReDoS.** Each `$(a)` matches as a group or as single characters, so n repeats with no terminator cost about 2^n steps. The impact is a local hang of `at context`. Fix: exclude `$(` from the single-character branch, or use the scan from finding 1.

**Command for the execution worker**
```
cd plugins/agents-core/lib && timeout 20 python3 - <<'PY'
from context_profile import command_word as w
for c in ('export KEY="x\nMIIabc/def+gh\ny"', 'export P="a;hunter2 b"', "MSG=$(cat <<'EOF'\nfix (see a) hunter2 more\nEOF\n) git log", 'P="a\\"b hunter2 x" ls'): print(w(c), flush=True)
w("A=" + "$(a)" * 32)
PY
echo "exit $?"
```
Expected now: `def+gh`, then `hunter2` three times, then `exit 124` (timeout). After the fix: no fragment printed, and `exit 0`.

**Passes**
- A01: `--session` goes through `SESSION` (`sup_state.py:62`), which rejects `/`, `.` and `*`. `--transcript` reads a path the user already has access to.
- A05: the only subprocess is `git` with a fixed argument list and no shell. A08: `json.loads` only. A03: standard library only.
- A09/A10: the exit 3 message carries no path or content, and the module writes no file or log. The Read table prints only extensions matching `[a-z0-9]{1,8}`. Malformed field types can raise an uncaught traceback, but I found no path that puts transcript values in it.
- Secrets: I found none in the diff. The test session id is a dummy. I did not search git history because nothing suggested a leak.