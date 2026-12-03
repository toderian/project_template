# Task: `task_size.measure` handles paths git quotes

Project: the agents-template plugin marketplace (bash + python3 stdlib). Targeted test:
`python3 scripts/tests/test_task_size.py` (about 30 s). Do not run `scripts/tests/run-all.sh`.

## Goal
`measure()` in `plugins/agents-core/lib/task_size.py` reads `git diff --numstat` and `git ls-files --others`
as text. Git C-quotes any path with non-ASCII bytes, a double quote, a backslash or a control character
(`"caf\303\251.py"`), so such a file is looked up under the quoted name: a new text file is reported as
binary and a modified one as `0 -> 0 (new)`, and size flags are missed. Make every path `measure()` reports
the real path, for any file name git can hold.

## Files (fence)
- `plugins/agents-core/lib/task_size.py`
- `scripts/tests/test_task_size.py`
Nothing else.

## Interface
`measure(repo, base, exclude=RUNS_DIR) -> Report` keeps its signature and its row format. No new module,
no new dependency. Prefer NUL-separated git output (`-z`) over `core.quotePath=false`: the latter still
quotes `"`, `\` and control characters.

## Tests (write first, see them fail, then implement)
Add one test method to `scripts/tests/test_task_size.py` using the file's existing `repo()` helper:
- tracked `src/ü.py` grown from 2 to 4 lines -> row `| src/ü.py | 2 | 4 | +2 | code |`;
- untracked `src/café.py` with 130 lines -> row `| src/café.py | 0 | 130 | +130 (new) | code |` and
  `café.py (new, 130)` in `Flagged:`;
- untracked `src/q"x.py` with 2 lines -> row `| src/q"x.py | 0 | 2 | +2 (new) | code |`.

## Examples
- before: `| "caf\303\251.py" | – | – | binary | binary |`  after: `| src/café.py | 0 | 130 | +130 (new) | code |`
- a renamed file is still measured as delete + new (`--no-renames` stays).

## Risk
`git diff --numstat -z` puts each record as `added<TAB>deleted<TAB>path<NUL>` when renames are off; a
binary file still has `-` counts. Keep the existing tests green.

## Check
`python3 scripts/tests/test_task_size.py` and `python3 scripts/build.py --check` both pass.

## Done
Commit once in the AGENTS.md format (`type: summary`, then `What changed:` / `Why:` / `Checks:`). Do not
push. Reply: files changed, checks run with their result lines, anything left open.
A decision this brief doesn't make: stop and report NEEDS_CONTEXT instead of guessing.
