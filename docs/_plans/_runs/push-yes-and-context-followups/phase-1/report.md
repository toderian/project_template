## Status: DONE
## Summary: P1 and fix round 1 are done. A yes that names the parked branch or tag releases the push, and an unrelated message keeps the parked action. `run-all.sh` passes.

The Write tool refused the report file ("subagents return text"), so `docs/_plans/_runs/push-yes-and-context-followups/phase-1/report.md` does not exist. The execution worker needs to save the report from this reply.

**Behaviour**
- **What counts as a yes:** one line of at most 80 characters. It starts with a yes word and continues only with filler words (push, merge, it, the, to, release, please) or refs of the parked action. Ref matching is exact per token, and `1.28.0` matches the tag `v1.28.0`.
- **Plain yes:** counts only if no other owner prompt came since the park, within 10 minutes. The grant stays tied to the session and harness PID, one use only.
- **Named yes:** a yes that names a parked ref releases it within 30 minutes (`REF_TTL`), whatever was said in between.
- **Unrelated message:** marks the entry stale but keeps it. A bare yes on a stale entry releases nothing. The hook sends the agent an `additionalContext` line saying to issue the push again and repeat `Needs you:`.
- **A "no":** a prompt starting with no, nope, don't, dont, stop, wait or cancel deletes the entry, and so does an entry older than 30 minutes. A stale entry does not block parking a new action.
- **Blocking item from the review:** the tags were already collected before `require_confirmed`. I also added the tags to the key, so the yes binds to the whole command and does not release a plain `git push origin master`. The hook tests use the exact release push line: it passes once, and a replayed yes parks again.
- **Advisories:** all done, covered by the new tests.
  - Exact ref match.
  - `pr_merge` parks with no refs, so it gets only the short path and the same hint.
  - "no" deletes the entry.
  - No fence change was needed, because `park` only takes extra arguments.

**Tests**
- `python3 scripts/tests/test_git_rules.py`: 24 tests OK.
- `test-hooks.sh`: 1195 passed, 0 failed. It took 339 s, so I ran it under `at job run --wait`.
- `bash scripts/tests/run-all.sh`: `run-all: ok`.

## Concerns
- I wrote the tests after the code, not before. I did not run them against the old code.
- A bare `git push origin master v1.0` (a tag without `refs/tags/`) is not recognised as a tag, so naming it in a yes won't match.
- I did not edit `pr_merge.py`. It calls `park` with no refs, so a merge has no named-yes path.

## Files changed
- `/home/vi/work/vitalii/repos/project_template/plugins/agents-core/lib/grants.py`
- `/home/vi/work/vitalii/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh`
- `/home/vi/work/vitalii/repos/project_template/plugins/agents-core/hooks/owner-grant.sh`
- `/home/vi/work/vitalii/repos/project_template/scripts/tests/test_git_rules.py`
- `/home/vi/work/vitalii/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh`

## Not checked
- Codex-side rendering of the `additionalContext` output.
- Whether a real harness delivers a UserPromptSubmit `additionalContext` line, as opposed to the hook output only.

Report: docs/_plans/_runs/push-yes-and-context-followups/phase-1/report.md (not written)