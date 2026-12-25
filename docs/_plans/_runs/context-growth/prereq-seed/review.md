Verdict: PASS

Independent read-only check of `plugins/agents-core/seed/AGENTS.md`, base 382ae54, branch feat/context-growth, HEAD 382ae548a69c17146843b46d741bc33f951c936c.

## 1. Text identity: PASS

`diff <(git show 382ae54:$F | tr -s '[:space:]' ' ') <(tr -s '[:space:]' ' ' < $F)` with `F=plugins/agents-core/seed/AGENTS.md`: no output, exit 0.

## 2. Structure: PASS

A script walked both files line by line. Exactly 5 differences, each `new == old[N].rstrip() + " " + old[N+1].lstrip()`; all other lines are equal. No second line is blank or starts with a list marker, heading mark, table bar, code fence or quote mark. No first line ends in a Markdown hard break.

| Old lines | New line | Length (characters) | Kind |
|---|---|---|---|
| 27+28 | 27 | 128 | list item, **Test** |
| 39+40 | 38 | 147 | list item, **Evaluation-driven** |
| 147+148 | 145 | 146 | list item, `.prompts/` |
| 154+155 | 151 | 156 | list item, `tools/python/` |
| 197+198 | 193 | 148 | HTML comment, TODO-FILL |

The implementer report gives 130, 149, 148, 158, 148. The first four differ by 2: probably bytes against characters (each has an em dash). No effect on the text.

## 3. Line count: PASS

`wc -l`: 193 (198 at 382ae54).

## 4. Files outside docs/_plans/ that differ from 382ae54: PASS

| File | From the seed? |
|---|---|
| `plugins/agents-core/seed/AGENTS.md` | the source edit |
| `plugins/agents-core/hooks/tests/test-hooks.sh` | no |
| `plugins/agents-core/lib/at.py` | no |
| `plugins/agents-core/lib/context_profile.py` (added) | no |
| `scripts/tests/run-all.sh` | no |
| `scripts/tests/test_context_profile.py` (added) | no |

`scripts/build.py` regenerated nothing from the seed: it never mentions `seed`, and no other changed file derives from it.

## 5. Line-width rule: PASS (none found)

Searched `AGENTS.md`, `README.md`, `scripts`, `plugins`, `.github` for width and line-length patterns; no editorconfig, markdownlint or prettier config in the root. No rule limits the seed's line width. The only length check found on lines (`scripts/tests/test_sup_land.py:849`) is on command output. The seed has a line-count budget only.
