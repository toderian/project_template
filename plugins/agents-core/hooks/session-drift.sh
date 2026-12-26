#!/bin/bash
# SessionStart hook: say once, in one line, when this repo has fallen behind the plugin seed
# (routing rows, removed skill ids, seed plugins, permission rules, legacy tree). Both Claude Code
# and Codex add a SessionStart hook's stdout to the model's context, so the agent can offer
# agents-core:setup-project instead of the drift waiting for someone to run `at doctor`. It also
# says when the installed plugin cache is older than the marketplace (`at update`), in any cwd, and
# in one line which other sessions are live in this repo (`at sessions --notice`).
#
# Never blocks and never fails a session: prints nothing for a current or never-seeded repo on a
# current cache with no other live session, and exits 0 whatever happens (missing jq or python3, not a git repo, unreadable files).

# A peer check (`at peer run`) starts a nested session; the notice is noise there.
[ -n "${AT_PEER_DEPTH:-}" ] && exit 0

INPUT=$(cat 2>/dev/null)
CWD=""
SESSION=""
if command -v jq >/dev/null 2>&1; then
  CWD=$(printf '%s' "${INPUT}" | jq -r '.cwd // empty' 2>/dev/null)
  SESSION=$(printf '%s' "${INPUT}" | jq -r '.session_id // empty' 2>/dev/null)
fi
CWD=${CWD:-$PWD}

AT="$(cd "$(dirname "${BASH_SOURCE[0]}" 2>/dev/null)/.." 2>/dev/null && pwd)/bin/at"
if [ -x "${AT}" ] && command -v python3 >/dev/null 2>&1 && cd "${CWD}" 2>/dev/null; then
  "${AT}" doctor --drift 2>/dev/null
  # the id leaves this session out of the list
  CLAUDE_CODE_SESSION_ID="${SESSION:-${CLAUDE_CODE_SESSION_ID:-}}" "${AT}" sessions --notice 2>/dev/null
fi
exit 0
