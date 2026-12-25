# Open findings, phase 1 fix round 1

Merged by site from review-spec.md, review-quality.md and review-security.md. Line numbers are those of the
working-tree files (`pre-fix-1.patch` snapshot). The spec and quality reports cite some lines at other numbers
(about 47 higher in the module); their numbers are given as "report: N".

Contract for items 3 and 4 (shared root): print the command word, never an argument or a value. A command whose
word cannot be found safely is counted under one fixed label (`(other)`) instead of printed.

1. [C] (diff) plugins/agents-core/lib/context_profile.py:131-134 (report: 178-181) — a second `invoked_skills` attachment with `"skills":[]` follows the full one and overwrites the list, so the skills table and the CUT mark vanish (A1). Input: full record, then an empty-skills record (it also carries `skillsToReload`, `reloadTexts`), after one compaction boundary. A boundary must still clear the list.
   Source: phase-1/review-spec.md (1)
2. [I] (diff) scripts/tests/test_context_profile.py:165-170 (report: 165-170, 520-526; module skip at context_profile.py:78-80) — the test stays green with the `LEADING_TYPE` skip removed, because the junk line fails `json.loads` and is dropped anyway. The skipped line must be valid JSON of an unwanted type that would change a result if parsed, or the test must assert `json.loads` is not called on it.
   Source: phase-1/review-spec.md (2), phase-1/review-quality.md (7)
3. [C] (diff) plugins/agents-core/lib/context_profile.py:42-45 (report: 89-92) — a command that is only an assignment with `/` in the value matches no preamble, and `rsplit("/")` prints a secret fragment. Input: `KEY=abcd/EfGh123` prints `EfGh123`.
   Source: phase-1/review-quality.md (1)
4. [I] (diff) plugins/agents-core/lib/context_profile.py:30-34 (report: 30, 78, 79) — `PREAMBLE` cuts inside quoted, escaped or nested shell values, so part of a value is printed as the command word. Inputs (`\n` is a real newline):
   - `export KEY="x\nMIIabc/def+gh\ny"` prints `def+gh`
   - `export P="a;hunter2 b"` prints `hunter2` (the `cd`, `set`, `source` branch is the same one)
   - `export PW="a;hunter2 x" && run` prints `hunter2`
   - `export PW="x; hunter2 y"; ls` prints `hunter2`
   - `MSG=$(cat <<'EOF'\nfix (see a) hunter2 more\nEOF\n) git log` prints `hunter2`
   - `P="a\"b hunter2 x" ls` prints `hunter2`
   - `PW=correct\ horse cmd` prints `horse`
   - ``PASS=`echo hunter2 | base64` run`` prints `hunter2`
   Source: phase-1/review-security.md (1), phase-1/review-quality.md (2, 3, 4), phase-1/review-spec.md (3)
5. [I] (diff) plugins/agents-core/lib/context_profile.py:127-130 (report: 176) — a queued prompt with a pasted image has a list in `prompt`; `str()` counts the base64 as characters, so "prompts" takes nearly all growth of that interval. Input: `queued_command` whose `prompt` is a text block plus an image block; the image weighs `IMAGE_CHARS`.
   Source: phase-1/review-quality.md (5)
6. [I] (diff) plugins/agents-core/lib/context_profile.py:137-138 (report: 185) — an image file attachment (`@shot.png`) goes through `len(json.dumps(item))` with its base64, so "attachments" swamps the tool sources. It should weigh `IMAGE_CHARS`.
   Source: phase-1/review-quality.md (6)
