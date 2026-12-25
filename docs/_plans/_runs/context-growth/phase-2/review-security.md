## Status: DONE
## Verdict: PASS
## Categories checked: A01, A02, A03, A05 Injection, A08, A09, A10; LLM01, LLM02, LLM05, LLM06, LLM10; ASI01, ASI05, ASI06, ASI08. A04 and A07 do not apply: no crypto or authentication in the diff.
## Findings:
1. [M] (diff) plugins/agents-core/hooks/run-guard-remind.sh:19 — Low, A06: the new sentence names "the step the first open row is in", but three outputs of `run_guard_open` carry no row ("not started", "every phase is committed", "the state file is missing"). In those cases the agent gets no reference to read again. Line 18 already had this gap. Optional fix: add "with no open row, use the step the line above names".
2. [M] (pre-existing) plugins/agents-core/hooks/lib/run-open.sh:85,96,98,101 — Low, LLM01/ASI06: state paths and task IDs from the marker reach the model with no character filter or length cap, unlike the phase and status cells (line 25). An attack needs a hostile directory or file name that the session armed, or write access to the owner's guard directory. Follow-up: strip control characters and cap the length.
3. [M] (pre-existing) plugins/agents-core/hooks/lib/run-open.sh:22 — Low, LLM10: `first_open_row` reads `state.md` without the 1 MiB cap that `read_capped` gives other reads. A very large file with no open row delays session start. Follow-up: read through `read_capped`.
4. [M] (pre-existing) .gitignore:7-8 — Low, A02: `.creds/` is ignored but no `.env` pattern is present. No secret was found in this diff. Follow-up: add `.env`.
## Tests at risk: none. The diff adds three reminder assertions and removes none. The "plain and capped", DONE-marker, no-marker and missing-`jq` cases remain.
## Summary: The diff changes only fixed text in the hook; it adds no data source, command, file read or permission.
Report: docs/_plans/_runs/context-growth/phase-2/review-security.md

## What the diff adds
- **Output:** one `echo` line is replaced by two. Both are double-quoted literals with no variable, backtick or `$(`, so nothing expands.
- **Execution and reads:** none added. `run-open.sh`, `plan_receipt.py`, `hooks.json` and `hooks.codex.json` are not in the diff.
- **Tests:** `"${want}"` is quoted inside the `case` pattern, so it matches literally. The payload is still built with `jq --arg`.
- **Agency:** the text grants no permission and skips no gate. Loading the skill is now conditional, but the Stop hook does not depend on that and is unchanged.
- **Secrets and rule A7:** a pattern search of the diff found no key, token assignment, private key, UUID-shaped session id, or home or temporary path. Downstream and private tool names were not checked, because the brief keeps those terms out of files.

## What reaches the model (unchanged by this diff)
- **Session id:** reduced to `A-Za-z0-9._-` before it forms the marker path. It cannot contain a slash, and `.` or `..` fails the `-f` test.
- **Marker:** `at run-guard arm` writes it with mode 0600 in a 0700 directory. It supplies the paths and task IDs of finding 2.
- **`state.md`:** only the first open row's phase (at most 10 characters) and status (at most 30), both allowlisted. No free text from the file is printed.
- **Printing:** the open list goes through `printf '%s'`, so it is neither a format string nor evaluated.
- **`plan_receipt.py`:** runs with `python3 -I` and a quoted path, only for a coordinator marker with no open row. It prints nothing on stdout; the hook discards stderr.
- **Exposure:** the output can hold an absolute local path, which goes to the session context. The hook writes no log or file.

## When the hook fails
- Missing `jq`, an absent marker or an unloadable `run-open.sh` exits 0 with no output. The session continues without the reminder.
- This silent failure is acceptable because the reminder is advisory. Missing `jq` also turns the Stop guard off, but that hook says so on stderr (`run-guard.sh:68`).
- If `python3` is missing, the receipt check reports the run as still open, which is the safe direction.

## Not checked
- No test was run (read-only tools). The implementer reports that `test-hooks.sh`, with the three new cases, has not run; the execution worker must run it before the commit.
- Git history was not searched, because nothing in the diff suggested a leak. The moved skill text was out of scope, apart from the pattern search.