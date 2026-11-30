## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
## Findings: 6 (C:1 I:1 M:4)
1. [C] plugins/agents-core/hooks/require-subagent-status.sh:47: the new send-back line uses backticks inside double quotes, so bash runs `` `Report: <path>` `` as a command substitution. I ran it on a reply with no status block. Every send-back now prints `command substitution: line 47: syntax error near unexpected token 'newline'` to stderr, and the instruction reads "When the brief names , end the block". The subagent being sent back never learns the `Report:` rule, and it gets shell errors as its next instruction. test-hooks.sh:959 notes that the harness reacts to error text in a hook's stderr. No test checks this text. Fix: single quotes or `\``.
2. [I] require-subagent-status.sh:31-34: the hook overwrites any existing `.md` under a `_runs/` tree. Example: a reply line `Report: docs/_plans/_runs/<run>/state.md` replaces the run ledger. A misquoted path from an earlier phase replaces that phase's review, and the evidence is lost. Fix rounds already write to `report-fix-<R>.md` and re-reviews to `re-review-<R>.md`, so no planned flow needs to overwrite. Refusing an existing file (`set -C`, or `[ ! -e ]`) costs one line and also covers the symlink case.
3. [M] require-subagent-status.sh:28: the awk `Status:` pattern is looser than the grep gate on line 22, which requires a status value. The status block comes last in an implementer reply. Example: a Test plan that quotes `Status: foo` and then `Report: docs/_plans/_runs/x/phase-3/review.md` (say, as a test input in a code block) sends the whole reply to phase 3's file. Use the same regex as the gate.
4. [M] require-subagent-status.sh:32-34 and test-hooks.sh:866-869: three guards are not proven by a test:
   - `//*` is dead code: any absolute or empty path already fails the `/docs/...` pattern, so the abs.md case passes without that branch.
   - The missing-dir case passes without `-d`, because the redirect fails silently.
   - `! -L` has no test, and it checks only the last path component, so a symlinked directory still gets written through.
5. [M] references/runtime-claude.md:63: the `jq -js ... | last` line is correct on the 19 finished output files. In each, the final message is thinking plus one text block, one JSON line per block. On the 2 files of agents still running (a13db5218e54e2ea3, a4f25b67e1fa2aa86) it returns an earlier interim text and writes that. Add "after the completion notice". I saw no final message with more than one text block. If one occurs, `last` keeps only its last block.
6. [M] plugins/agents-core/agents/implementer.md:51 (as the brief requires) puts the full implementer report into the parent's context. subagent-protocol/SKILL.md:60-61 still says the parent holds "never a report body", and the two now contradict each other. Reword one of them.

## Evidence
- Byte-exact write: `jq -j` reads straight from INPUT, so `$(...)` does not strip trailing newlines. The cmp test at test-hooks.sh:861 fails under `jq -r`, because the message ends in `\n` and `-r` adds another. Cwd with a space is covered ("rpt repo").
- Which `Report:` line is used: the first one after the first `Status:` line. A reviewer whose Evidence quotes another report's `Report:` line is safe, because its own line in the leading block wins. The exposed case is item 3.
- Fail open: write errors are silenced by `{ } 2>/dev/null`. No `set -e`. A missing cwd skips the write. Exit stays 0.
- test-hooks.sh: 427 passed, 0 failed. Moving `check()` earlier is fine. The ".. path", "outside _runs" and "non-.md" cases each fail without their guard. Item 4 lists the cases that do not.
- briefs.md: the wording is clear, 16245 to 15877 bytes. Each `Report:` line carries only the path.
- Consequences:
  1. Callers: the send-back stderr text is consumed by the harness; that text is now broken (item 1).
  2. Helpers: gawk `match`/RLENGTH is fine. `case` globs `*` across `/`, which is intended.
  3. New path: writes `last_assistant_message` to a file under the repo's `_runs/`. It logs nothing. Overwrite is item 2.
  4. Same invariant elsewhere: task_brief.py still writes `Report path:` into brief.md. An implementer who writes that file itself and then replies briefly with `Report:` gets its own file overwritten by the short reply.
  5. Failure paths: silent skip, and the orchestrator falls back to the jq line. Nothing is persisted on failure.
  6. Inputs: `..`, `.txt` and `docs/notes` each fail their own check. abs and missing-dir do not (item 4).

Files: /home/vi/work/repos/project_template/plugins/agents-core/hooks/require-subagent-status.sh, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/plugins/agents-core/skills/execute-plan/references/runtime-claude.md