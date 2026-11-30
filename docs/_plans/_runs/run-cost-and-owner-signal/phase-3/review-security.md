## Status: DONE
## Verdict: PASS

I ran the hook with crafted JSON in a scratch guard dir. Nothing exploitable found. Both findings below are minor and neither blocks.

## Categories checked
- **A03 injection (shell, word-splitting, path traversal):**
  - `session_id` is filtered with `tr -cd 'A-Za-z0-9._-'` (context-guard.sh:27), then checked again by `run_watch.ID_RE` in at.py.
  - Payloads I tried: `..`, `.`, `../x`, `$(touch …)` and `x;touch p`. They become `..`, `.`, `..x`, `touchS…` and `xtouchp`. The `[ -f ]` test then fails, so the hook exits 0. Nothing was written outside the guard dir and nothing ran.
  - `tool_input.command` only goes to `grep -E` as data. Output JSON is built with `jq --arg`. Nothing is passed to `eval`.
- **A01 access / arbitrary file read:**
  - The hook passes `transcript_path` to `last_context`. Only an integer (the sum of usage fields from a JSON line) reaches stdout and `.ctx`. A file that is not a transcript, such as `/etc/passwd` or a directory, gives no output and exit 0.
  - The path comes from the harness, not from the model, so this is acceptable local trust.
- **A05 / A08 hostile-repo config through `cwd`:**
  - I set `core.fsmonitor` and `core.pager` to `touch` commands in the target repo. `git config agents.contextBudget` ran neither, because a plain config read runs no hooks, fsmonitor or pager.
  - bin/at runs `python3 $HERE/../lib/at.py`, so `sys.path[0]` is lib/, not cwd. A planted module in cwd cannot load.
  - An unreadable `cwd` makes `cd` fail and the hook exits 0.
- **Control bytes in output and notifications:**
  - `.ctx` is re-read with `tr -cd '0-9' | cut -c1-9`. A test file with `\x1b[31m` came out as `31`.
  - In the HANDOFF branch, the `IDS` text goes through `ascii` (removes `\r`, `\t`, newlines and everything outside 0x20-0x7E) and is capped at 100 characters. `write_status` filters and caps the text again (300). The run_watch.py HANDOFF path uses `_ascii(...,300)`.
  - Transcript text never reaches a notification. Only token counts do.
- **Fail-open / fail-closed:**
  - These cases all exit 0 with no output: a supervised session, no marker, a DONE marker, no jq, no transcript, a Codex rollout, an `at` error, or a timeout (10 s).
  - Failing open is right here. The hook enforces a workflow budget, not a security boundary.
  - Failing to write `.ctx` gives no note and no HANDOFF release, which is the conservative choice.
- **Secrets:** the diff has no credentials. The new fixture `codex-rollout.jsonl` is synthetic.
- **LLM/Agentic (excessive agency):** see finding 1.
- **Failure-path data exposure:**
  - `.status` stores the transcript path (filtered by `ascii`) and a fixed HANDOFF text.
  - `at` stderr is discarded. No transcript content is logged or persisted.
- **Security tests:** none deleted or weakened. The test-hooks.sh, test_sup_digest.py and test_run_watch.py changes only add cases.

## Findings
1. [M] plugins/agents-core/hooks/run-guard.sh:183 — The session can release its own Stop guard. It can do this by writing `<guard>/<session>.ctx` itself, or by running `git config agents.contextBudget 1`, and then ending on `Run: HANDOFF`.
   - Impact: workflow only. The agent can already run `at run-guard disarm`, so this adds no new privilege.
   - If it matters, have the HANDOFF branch confirm `.ctx` against `at run-guard context` before letting the stop through.
2. [M] plugins/agents-core/hooks/context-guard.sh:51 — `AT` is built from `dirname "${BASH_SOURCE[0]}"`, which can be a relative path, and is used after `cd "${CWD}"`.
   - If the hook is started by a relative path, `at` is not found and the hook silently fails open. My first test run did exactly that.
   - In production hooks.json passes an absolute `${CLAUDE_PLUGIN_ROOT}`, so the effect there is none.
   - Fix by making the path absolute (`cd … && pwd`, as `notify_owner` already does).

## Tests at risk
None.

## Summary
The `session_id` filter blocks traversal and injection. `transcript_path` and `cwd` are harness-trusted and leak nothing but an integer. Notification text is ASCII-filtered and capped. Fail-open is appropriate. The diff is safe to land.
