## Status: DONE
## Verdict: PASS
No verified High or Critical `(diff)` bypass. **Run M1's check before merge: if it shows full access, M1 is High and the phase fails.**

## Categories checked
A01, A02, A05, A06, A08, A10, LLM01, LLM06, ASI02, ASI05. Static review; nothing was run.

`P` = `<p2 lane>/plugins/agents-core`; `H` = `P/hooks/coordinator-tools.sh`.

## First-audit findings
1. **closed**, H:99-127. Every listed `grep`, `head`, `tail` and `wc` file-read variant is refused, as are `|&`, here-strings and process substitution. A second pipe stage is checked as a filter and takes no file.
2. **closed** as reported, `P/lib/task_run.py:352-363,504`. A failed, hung or `OSError` probe gives `--sandbox read-only`; any other exception stops the dispatch. M1 is a separate path.
3. **closed**, `task_run.py:511-514`. The name has 48 random bits (uuid4) and network is off.
4. **closed**, H:46,67,78. `Write` cannot create a link, and existing outward links are resolved and refused.
5. **closed**, H:78. A path leaving the repository through a link fails `in_repo`. Another task's `_runs/<ID>` in the same repository can still be armed and read (Low).
6. **closed**, `runtime-codex.md:149`.
7. **closed**, H:194. `\#`, `$'\n'`, tab-`#` and here-strings are refused. `'#'` passes, but reaches `at` as a literal argument.

## Findings
1. **[M] Medium (diff, unverified)** `P/lib/task_run.py:512` — an owner's selected Codex profile may override `default_permissions`.
   - **Cause:** the base's `--sandbox read-only` flag is gone. The probe passes `-P validator` explicitly, so it cannot detect this.
   - **Effect:** the reviewer could run with full access.
   - **For the worker:** in a temporary `CODEX_HOME`, set `profile="wide"` and `[profiles.wide]` `sandbox_mode="danger-full-access"`. On 0.147.0 and 0.178.0 run `codex debug prompt-input -c 'default_permissions="r"' -c 'permissions.r.filesystem={":root"="read"}' x`. Expect a read-only filesystem or a configuration error.
   - **Fix if it fails:** use `--sandbox read-only` whenever a profile is selected.
2. **[M] Low (diff)** H:67,87 — `! in_repo` fails open.
   - **Cause:** if `git worktree list` fails, `in_repo` returns 1, so a memory directory inside the checkout counts as a zone.
   - **Fix:** return a distinct error and refuse on it.
3. **[M] Low (pre-existing)** H:88 — `Read /any/tasks/x.output` passes outside the repository, including another session's output. Fix: bind it to this session's task directory.
4. **[M] Medium (pre-existing)** `P/hooks/run-guard.sh:159` — `python3 -` puts the current directory on `sys.path`.
   - **Effect:** a `json.py` in the session directory can run inside the hook on a supervised worker's permission prompt, if `sup_state` or its imports load `json` (not read).
   - **Fix:** `python3 -I -`; line 161 already adds `lib`.
5. **[M] Low (pre-existing)** `P/hooks/lib/run-open.sh:76` — missing `-I`; see item 8.

## Item 8
- **The hook:** H:34 is its only Python call and has `-I`. `plan_receipt.py` imports only the standard library, so `-I` does not break it.
- **`run-open.sh:76`:** this hook never calls `run_guard_open`; `run-guard.sh:242` and `run-guard-remind.sh:15` do. For a script file, `sys.path[0]` is `lib/`, not the session directory. That directory is reachable only if the inherited `PYTHONPATH` has an empty, `.` or matching entry, which the coordinator cannot set through this hook. A planted module could then fake a valid receipt or run code. Low; add `-I`.

## Passes
- **Codex keys:** `approval_policy` and `writable_roots` are overridden, and no `--add-dir` is passed.
- **Scratch:** `mkdtemp` gives a random 0700 directory that is removed in `finally`; repository content cannot predict its name.
- **Transcript links:** only this session's `subagents/agent-*.jsonl`, and only through a task-output link.
- **Tests:** no security test was removed; the read-only assertions are stricter.
- **New bypasses from this round:** no confirmed High or Critical.

## Not checked
Whether an `at` subcommand prints a file the caller names: `at.py` was outside the reading list. The hook does not restrict `--brief`, `--out` or `--state` paths, and `at peer run --brief <file> --out <file>` passes it (pre-existing). A worker should check whether `at` confines those paths.

## Summary
PASS: the `grep` file read is closed and all seven findings are resolved. Settle M1 before merge.
