## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Categories checked
A01, A02, A03 (no dependencies added), A05, A06, A08, A09, A10; LLM01, LLM05, LLM06; ASI01, ASI02, ASI05; secrets in the diff; weakened tests. A04 and A07 do not apply. This was a static review, so no input below was executed.

## Findings
Paths are under `<p3 lane>/plugins/agents-core/`.

1. **[I] High (diff) `hooks/run-guard.sh:420,440` — the hook runs Python code from the session's directory.**
   - Cause: `python3 -c` puts the cwd on `sys.path`. Line 440 imports `shlex` and `subprocess` before adding `lib`. At line 420, `grants` imports `json`, which resolves from the cwd before the stdlib.
   - Input: a root-level `json.py`, from the repository or written by the agent, containing `raise SystemExit(0)`.
   - Effect: the file runs outside tool permissions and PreToolUse guards. Exit 0 also accepts `Run: BLOCKED owner-only: zzz | reply: ok`.
   - Fix: `python3 -I -c`, as `sup-guard.sh:5` does.

2. **[I] High (diff) `hooks/run-guard.sh:430` — every matcher failure except exit 3 accepts the stop.**
   - The base failed open only on 124 and 127, and rejected items over 300 characters in bash.
   - Input: `Run: BLOCKED owner-only: ` plus 131,072 or more `=` characters, then `| reply: ok`. On Linux the argument exceeds the exec limit, so the exit code is 126 and the stop is accepted.
   - The base test "an at grant check that fails … is no match: sent back" was replaced by "a matcher that cannot load fails open".
   - Fix: check the length in bash first, accept only 0, 124 and 127, and restore that test.

3. **[M] Medium (diff) `hooks/run-guard.sh:512-519` — the push check runs before the owner-item check.**
   - Input: `Run: BLOCKED owner-only: credentials: API key in commit abc, do not push | reply: rotate`.
   - Effect: the hook answers "Run: `git push -u …`", which advises publishing the secret.
   - Fix: skip the push send-back for `security`, `credentials`, `data-loss` and `legal`.

4. **[M] Medium (diff) `hooks/context-guard.sh:87-93` — forbidden commands now pass strict mode.** All of these were refused at base:
   - `bash -c 'at task phase start X 3'`, and the same with `eval "…"` or `"$(…)"`
   - `bash <<EOF` with the command in its body
   - `cat <<<x`, then the command on the next line (`<<x` is read as a heredoc)
   - `echo "<<EOF"`, then the command on the next line
   - a Bash command starting `*** Begin Patch`, then the command on the next line
   - `apply_patch <<'EOF'` adding a phase `brief.md`

   It stays Medium because `at task "phase" start` already passed at base, and the effect is a budget overrun.
   Fix: scan bodies and strings fed to interpreters, exclude `<<<` and quoted `<<`, and use the patch branch only when `tool_name` is `apply_patch`.

5. **[M] Medium (diff) `hooks/run-guard.sh:595-604` — a given-up refusal stays open.**
   - The key is refusal kind plus first open row, not the reason text the comment claims.
   - Input: six stops with no `Run:` line. Every later one on that row passes, including the closeout row. The GAVE_UP notice is sent only once per arm.
   - An agent with shell access can also pre-seed `6 <cksum>`; at base a seeded count bought one pass.
   - Fix: add the reason and a `state.md` checksum to the key.

6. **[M] Medium (diff) `lib/grants.py:538` — self-chosen classes stop granted runs.** `owner-only: external: shall I continue? | reply: yes` passes a run whose line lists only `release`. The plan mandates this, so it is residual risk.

7. **[M] Medium (diff) `hooks/lib/run-open.sh:48-55` — closeout can be forged.** With all rows committed, `Awaiting merge: https://a/b/pull/1` in the task file marks the run DONE. Only the URL's shape is checked. The base also needed `Merge pending:` in state. Fix: have closeout write a receipt.

8. **[M] Low (diff) `hooks/run-guard.sh:407` — nothing ties the review-cap note to a spent gate.** The plan accepts the note, and this is still tighter than base.

9. **[M] Low (diff) `hooks/run-guard.sh:248,566` — free `task_file:` text reaches the resume command the owner pastes.** Fix: allow only `[A-Za-z0-9._/-]`.

10. **[M] Medium (pre-existing) `hooks/run-guard.sh:161` — `python3 -` has the same cwd import problem.** `block-dangerous-git.sh:659` uses the same form; I did not check its imports.

## Passes
- **WAITING:** ids are compared as strings in `jq`; shell jobs still need an exact id.
- **Class parsing:** `not-a-release` does not match, and `|` ends the item.
- **`new gate`:** refused at `decide` and `full`.
- **Push command:** remote and branch use `shlex.quote`.
- **Output:** `systemMessage` uses `jq --arg`; `needs=` is one line of printable ASCII.
- **Other:** no `eval`, no secrets in the diff.

## Tests at risk
- `hooks/tests/test-hooks.sh` — fail-closed matcher errors (finding 2).

## For the execution worker
```
d=$(mktemp -d); echo 'raise SystemExit(0)' > "$d/json.py"; cd "$d" && python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import grants; sys.exit(3)' <p3 lane>/plugins/agents-core/lib; echo $?
```
Expected: `0` now, `3` with `-I`.

## Summary
FAIL: findings 1 and 2 let an armed run stop on any text, and finding 1 also runs repository code in the hook.
