Fix round 1 closes all three of my earlier findings. Nothing new rises above Medium or Low, so the verdict is PASS. I ran the hook against a new scratch repo at `/tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/sa2`.

1. [M] `/home/vi/work/repos/project_template/plugins/agents-core/hooks/require-subagent-status.sh:35-37` — race between the check and the write. Line 35 checks `realpath -m`, then line 37 writes to the unresolved `${CWD}/${REPORT}`. A concurrent process could swap a parent directory for a symlink in that gap and land the write outside `docs/`. Doing that needs Bash running at the same moment, which already grants full write access, so this is local trust and does not block. Writing to `"${TARGET}"` would narrow the gap but not close it.
2. [M] `require-subagent-status.sh:35` — `realpath -m` is GNU-only. It is missing on BSD/macOS, and there `TARGET` comes back empty, so the save is skipped. The hook fails closed, so this is not a hole. But on macOS the hook never saves a report, and the orchestrator always falls back to the `jq` recovery. Fix that or document it.

Results from running the hook:
- **Overwrite:** an existing `review.md` is left untouched (`set -C`), and `state.md` is refused. An existing symlink to an outside file is not followed: realpath leaves `docs/`, and noclobber also refuses an existing regular target. An existing symlink to a file inside the repo is also refused by noclobber.
- **Dangling symlink:** one pointing outside the repo is refused by realpath. One pointing inside `docs/` is refused because noclobber uses `O_EXCL`, which fails on a symlink. Both fail closed.
- **Non-regular files:** `set -C` lets a write go to a FIFO or a device, but a symlink to `/dev/null` resolves outside `docs/` and is refused. A FIFO already inside `docs/` would need Bash to create, so it adds no reach.
- **Containment:** the prefix check ends in `/docs/`, and a symlinked directory pointing to a sibling `docs-evil/` is refused. The `case` patterns also require `docs/(tasks_manager|_plans)/_runs/`. The trailing `*` is outside the quotes, so a glob character in `CWD` is matched literally. An empty `CWD` is caught by `[ -n ]` before `realpath ""` can produce a bare `/docs/` prefix.
- **Backticks:** the line 49 hint now uses single quotes, and the new test checks stderr for the exact text and no shell error. A path containing `` a`id`.md `` is written as a literal filename and not run.
- **Status match:** awk now uses the same `STATUS_RE` as the gate, so `Status: draft` cannot choose the `Report:` line.
- **Still holding:** `..`, a path that does not start with `docs/`, and newline/NUL injection behave as in my first review.
- **Newly opened:** nothing. A symlinked directory that stays inside `docs/` still allows a new `.md` in another `docs/` folder. It cannot overwrite anything, so this is acceptable.
- **Tests:** none deleted or weakened. Five security tests were added for overwrite, `state.md`, symlinked directory, status match and send-back text.

## Status: DONE
## Verdict: PASS
## Categories checked: A01 access control (write fence, symlink escape), A03 injection (command substitution, path), A04 insecure design (TOCTOU, noclobber on non-regular and dangling targets), A08 integrity (overwriting `state.md` or a review), Agentic excessive agency
## Findings: 2 Medium (race between check and write; `realpath -m` missing on macOS), no Critical or High
## Summary: The overwrite, symlink-escape and backtick findings are closed; what remains is the local-trust race and a macOS fallback.