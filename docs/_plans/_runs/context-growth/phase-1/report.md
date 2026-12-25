## Test plan

All rows at one layer: `scripts/tests/test_context_profile.py`, running `at context` / `analyze()` on a synthetic transcript built in a temporary directory.

| Behaviour | Test |
|---|---|
| Compactions (trigger, before, after), per-segment first/max context, owner prompts, notifications, API calls, side chain ignored | `test_segments_and_compactions` |
| Context added per source (tool, MCP server, agent type incl. background result, prompts, attachments) | `test_growth_by_source` |
| Bash by command word, no argument or assignment text in output; Read extensions; images | `test_commands_extensions_images` |
| Skills re-attached at last compaction, 20,000-character cut marked | `test_reattached_skills` |
| Default at most 25 lines; `--segments`, `--detail` | `test_default_fits_25_lines` |
| Newest transcript of the checkout, `--session` | `test_transcript_discovery` |
| No transcript: exit 3, one stderr line | `test_no_transcript_exits_3` |
| Line over 1 MB read; skipped record types not parsed | `test_line_over_1mb` |

Fixtures: one generated transcript, under 30 lines; lines of 1.1 MB generated at run time.

## Reuse

| Existing code | Result |
|---|---|
| `sup_digest._context_of` | Reused (context of one API call). |
| `task_usage_compaction.counter` | Reused (validates `preTokens` / `postTokens`). |
| `task_usage_compaction.ClaudeCompactions` | Not usable: needs a verified dispatch event, matching session id and cwd, and returns report sentences, not per-segment numbers. |
| `sup_digest._usage_of` / `_transcript_usage` | Not usable: take raw lines and return usage only; this module needs content blocks and already holds the parsed record. |
| `scripts/study/session_spend.py` | Not usable: a study script outside the plugin (not shipped), usage and timing only. |
| `sup_workers.transcript` | Reused for `--session`. |

The audit script gave the attribution method and the command-word idea; its private command names were not copied.

## Checks

- `python3 scripts/tests/test_context_profile.py`: 8 tests, OK.
- `python3 scripts/build.py --check`: `build: ok`.
- `python3 scripts/tests/test_skill_commands.py`: 2 tests, OK.
- `bash scripts/tests/test-at.sh`: 1031 passed, 1 failed: `FAIL: migrated AGENTS.md is 205 lines (> 200)`. The phase touches no seed or migrate file; not re-run on BASE.
- Timing on a real 290 MB transcript: 2.4 s, default output 22 lines. No output of that run is stored.

## `git diff --stat`

```
 docs/_plans/_runs/cache-ttl-holders/state.md |  2 +-   (not this phase: dirty before it)
 docs/_plans/cache-ttl-holders.md             |  1 +    (not this phase: dirty before it)
 plugins/agents-core/lib/at.py                | 16 ++++++++++++++++
 scripts/tests/run-all.sh                     |  3 ++-
```

Untracked, so not in the stat: `plugins/agents-core/lib/context_profile.py` (282 lines), `scripts/tests/test_context_profile.py` (174 lines).

## For the reviewer

- "Owner prompt" is a user line or queued command with origin `human`; transcripts without an origin fall back to text shape. Peer messages are not counted.
- A background agent's result arrives as a task notification and is counted under its `Agent:<type>`.
- The cut mark relies on the harness's truncation sentence in the last 200 characters of the skill text.
- Command words come from local data: a shell keyword such as `for` shows as a word.

## Status: DONE_WITH_CONCERNS
## Summary: `at context` added with its module and tests.
## Concerns: one `test-at.sh` failure (migrated AGENTS.md 205 lines), apparently from before this phase; 282 module lines and 174 test lines, within the brief's size.
## Files changed: plugins/agents-core/lib/context_profile.py (new), plugins/agents-core/lib/at.py, scripts/tests/test_context_profile.py (new), scripts/tests/run-all.sh
## Not checked: full `run-all.sh`; `test-at.sh` on BASE; transcripts of older Claude Code versions.

## Fix round 1

Each new or changed test was seen failing before its fix.

1. Fixed: an empty `invoked_skills` record no longer overwrites the list; a boundary still clears it.
2. Fixed: the skipped line is now valid JSON and the test counts `json.loads` calls; it fails with the skip removed.
3. Fixed: an assignment is never read as a command word.
4. Fixed: `PREAMBLE` replaced by a small reader of plainly quoted words; any other form counts as `(other)`. One earlier expectation changed with it: a command after `K=$(...)` is now `(other)`.
5. Fixed: queued and user prompts with blocks weigh text plus `IMAGE_CHARS` per image (queued block shape confirmed on a real transcript).
6. Fixed: a `file` attachment with `content.type` `image` weighs `IMAGE_CHARS`. No real image `file` record was at hand (only `text` ones), so that shape is from the finding.

Checks: `test_context_profile.py` 11 tests OK; `build.py --check` `build: ok`.

## Fix round 2

Case "every at verb is classified for the coordinator fence": `context` added to `cl_verbs` in `plugins/agents-core/hooks/tests/test-hooks.sh`. It is a read verb the coordinator may run, listed as `models` and `status`-type verbs are. `coordinator-tools.sh` is unchanged: it allows any `at` verb it does not refuse, and its `--session` / path refusals cover only options that write or retarget; `at context --transcript|--session` only reads and prints counts and names.

Checks: `test-hooks.sh` 1733 passed, 0 failed; `test_context_profile.py` 11 tests OK; `build.py --check` `build: ok`.
