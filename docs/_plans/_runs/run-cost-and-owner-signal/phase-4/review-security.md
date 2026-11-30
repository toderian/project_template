**Audit of the phase 4 `Report:` save in `require-subagent-status.sh`**

1. [M] `/home/vi/work/repos/project_template/plugins/agents-core/hooks/require-subagent-status.sh:32` — the hook can overwrite any existing `.md` under `_runs/`, including `state.md` and other phases' review files. I confirmed this: `Report: docs/_plans/_runs/x/state.md` replaced `state.md` with the reply. An agent that gets the path wrong, or is prompt-injected by content it reviews, can wipe run state or forge another phase's PASS. A subagent with Bash can already do this, so it does not block. But it gives reviewers without a Write tool a write path. Fix: refuse `state.md`, and only write paths the brief names. A cheaper fix: require `/phase-N/` in the path and refuse to overwrite a file that already exists.
2. [M] `require-subagent-status.sh:31` — `[ -d ]` follows symlinks. I confirmed a write outside the repo: a symlink at `_runs/lnk` pointing to an outside directory let `Report: docs/_plans/_runs/lnk/pwn.md` create `outside/pwn.md`. The `! -L` check covers only the last path part, and there is a gap between check and write. Impact is limited because the name must end in `.md` and building the symlink needs Bash, which already gives full write access. This is acceptable local trust. Hardening: write only if `realpath -m` of the target starts with `$(realpath "$CWD")/docs/`.
3. [M] `require-subagent-status.sh:47` — the backticks inside the double-quoted `echo` are run as a command (a correctness bug, not a security hole). Running it gives `command substitution: line 47: syntax error near unexpected token 'newline'`. The send-back hint loses the `Report:` text ("When the brief names , end the block..."), and the syntax error goes to the model. Fix: use single quotes, or escape the backticks.

**Checks that passed (by running the hook in a temp repo):**
- `..` traversal is blocked: `phase-1/../../../../../out2.md` was skipped.
- `%2e%2e` is not decoded by the shell. It is a literal name, and the directory is missing, so it was skipped.
- A leading `./` was skipped.
- An absolute path (`//*`) was skipped.
- A trailing space plus CR is stripped by `sub(/[[:space:]]+$/...)`, and the write lands at the intended file.
- Newline injection is not possible because awk reads one line at a time. NUL cannot be held in a bash variable.
- `.git` and the hook directories cannot be reached without a symlink, because the path must start with `docs/...`.
- Unicode lookalikes (fullwidth `／`, `．．`) are plain filename bytes. They never form a `..` component, and the parent directory must already exist.
- Payload `cwd` is set by the harness. If it is wrong, the directory check fails and the hook skips the write.
- No status block: the reply is sent back with exit 2 and nothing is written.
- The message bytes are written exactly as received (`jq -j`).
- Failure-path exposure: the only thing written is the reply itself, into a path the agent chose. Nothing new is logged.
- No security tests were deleted or weakened.

## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control (file-write fence), A03 injection (path, newline, NUL, command substitution), A04 insecure design (TOCTOU, overwriting trusted files), A05 config (cwd trust), A08 integrity (forging verdicts in state.md or reviews), LLM/Agentic (excessive agency, prompt-injected path)
## Findings: 3 Medium (overwrite of state.md and other reviews; symlinked directory leaves the repo; backtick substitution on line 47), no Critical or High
## Tests at risk: none
## Summary: The fence stops traversal and encoding tricks. Remaining risks are overwriting files the run trusts and symlinked directories, both within the local trust Bash already grants. Fix the line 47 quoting.

Scratch repo used: /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/sa