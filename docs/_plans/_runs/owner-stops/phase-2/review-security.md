## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked
A01, A02, A05, A06, A08, A09, A10, LLM01, LLM02, LLM06, ASI02, ASI05, ASI06; secrets in the diff. Static review; nothing was run.

## Findings

1. **[I] High (diff)** `<p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh:103` — `grep` reads any file.
   - **Calls** (both refused at base, both pass now):
     - `at version | grep <home>/.env -e .`
     - `grep <home>/.creds/token -e . <run dir>/state.md`
   - **Cause:** the hook takes the first positional as the pattern, then also accepts `-e`. With `-e`, grep treats every positional as a file.
   - **Effect:** the coordinator can read secrets, repository code or other transcripts.
   - **Fix:** collect the operands and classify them after the loop, as `reads_own_results` in `sup_guard.py:362` does. If `-e` appears, every positional is a file. Add both calls as deny tests.

2. **[M] Medium (diff)** `<p2 lane>/plugins/agents-core/lib/task_run.py:494` — the reviewer sandbox may fail open on an older Codex.
   - **Cause:** `--sandbox read-only` is gone and nothing probes for profile support. A CLI that ignores `default_permissions` would use the owner's `sandbox_mode`, possibly full access. CI's minimum is 0.147.0; only 0.178.0 was tried.
   - **Fix:** probe first, as `task_blind._probe` does, and fall back to `--sandbox read-only`.
   - **For the worker:** with a temporary `CODEX_HOME` whose config sets `sandbox_mode="danger-full-access"`, run `npx -y @openai/codex@0.147.0 debug prompt-input -c 'default_permissions="reviewer"' -c 'permissions.reviewer.filesystem={":root"="read"}' x`. Expect a read-only filesystem. If it shows full access, this finding is High.

3. **[M] Medium (diff, unverified)** `<p2 lane>/plugins/agents-core/lib/task_run.py:494` — the fixed profile name `reviewer` can collide with configuration.
   - **Cause:** if Codex deep-merges config tables, a user or trusted-project `[permissions.reviewer.filesystem]` or `.network` entry adds writes or network. The blind profile disables network explicitly; this one does not.
   - **Fix:** use a random profile name per run and set `network.enabled=false`.
   - **For the worker:** repeat the command above on 0.178.0 with `[permissions.reviewer.filesystem]` `"/home"="write"` in that config. Expect no `/home` write.

4. **[M] Medium (diff)** `<p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh:44` — `under` also resolves the zone directory, so a symlinked zone moves the fence.
   - **Calls:** if the repository carries `_runs/<ID>` as a link to `<home>/.creds`, `Read <repo>/docs/tasks_manager/_runs/<ID>/token` passes. If `memory` links to the repository, `Write` to code passes.
   - **Limit:** the coordinator cannot create either link itself.
   - **Fix:** refuse a zone whose last component is a symlink.

5. **[M] Low (diff)** `<p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh:62` — the coordinator can widen its own read zone. `at run-guard arm /other/_runs/X/state.md` opens that whole directory. Fix: honour only run directories in the session's repository.

6. **[M] Low (diff)** `<p2 lane>/plugins/agents-core/skills/execute-plan/references/runtime-codex.md:149` — still documents `--sandbox read-only`.

7. **[M] Medium (pre-existing)** `<p2 lane>/plugins/agents-core/hooks/coordinator-tools.sh:218` — `at update # --check` passes. The shell drops the comment and installs plugins. Fix: refuse plain words starting with `#`.

## Passes
- **Memory paths:** `..`, outward and dangling links, and trailing slashes are refused. Settings, run state and code are not writable, except through finding 4. Injected text can persist in memory; the plan accepts memory writes.
- **Task outputs:** repository targets are refused. A link can reach any subagent transcript in the same project, but only through a link the coordinator cannot create.
- **Pipes and `date`:** `tee`, `sh`, `xargs`, `sed`, `awk`, file redirects, `|&`, `||`, `;`, newline, substitution, `date -s` and `date -f` are all refused.
- **`at` fences:** `--serve` and `--health` prefixes, `=` forms and quoted forms are refused, as are `pr ready`, `check`, `job run`, `task run` and `lease run`. `lease take` rejects `--`.
- **Question gate:** the mode comes from the hook registration, not the tool call. A missing or unknown mode runs the full fence. Whether Codex fires the hook for these tools is unverified.
- **`sup_guard.py`:** traversal, outward links, `-f`, `-r` and `--files0-from` are denied; `-e` is handled correctly.
- **Scratch directory:** random name, created 0700, removed after the run. By the profile, the repository, home and `/tmp` stay read-only.
- **Secrets:** none in the diff.

## Tests at risk
None deleted. The `--sandbox read-only` assertion now checks only the profile name.

## Summary
FAIL on finding 1, an arbitrary file read through `grep … -e`. Resolve finding 2's 0.147.0 check before merge.
