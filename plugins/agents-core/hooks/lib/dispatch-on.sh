#!/bin/bash
# Shared by dispatch-mode.sh and require-subagent-status.sh: is dispatch-first mode (agents-core:dispatch-first) on.
# Source this file; it defines functions only.

# dispatch_owner_session: false in sessions the owner does not type in (the env list grants.py NO_OWNER_ENV uses, plus
# topics and peers) and in headless sessions (CLAUDE_CODE_ENTRYPOINT sdk-*).
dispatch_owner_session() {
  local v
  for v in AGENTS_SUPERVISOR AGENTS_SUP_TASK AGENTS_SUP_TOPIC AGENTS_NO_OWNER_INPUT AT_PEER_DEPTH; do
    [ -n "${!v:-}" ] && return 1
  done
  case "${CLAUDE_CODE_ENTRYPOINT:-}" in sdk*) return 1 ;; esac
  return 0
}

# dispatch_dir: where the session files (`on` or `off`) live
dispatch_dir() { printf '%s\n' "${AGENTS_DISPATCH_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/dispatch}"; }

# dispatch_mode_on <session id> <cwd>: the session file wins over `git config --local agents.dispatch first` of the
# cwd's checkout. Off in a session dispatch_owner_session refuses and for a session id that is not a plain file name.
dispatch_mode_on() {
  local sid="$1" cwd="$2" s="" f
  dispatch_owner_session || return 1
  case "${sid}" in ""|[!A-Za-z0-9]*|*[!A-Za-z0-9._-]*) return 1 ;; esac
  f="$(dispatch_dir)/${sid}"
  [ -f "${f}" ] && s=$(head -c 8 "${f}" 2>/dev/null)
  case "${s}" in on*) return 0 ;; off*) return 1 ;; esac
  [ -n "${cwd}" ] && [ -d "${cwd}" ] || return 1
  [ "$(git -C "${cwd}" config --local --get agents.dispatch 2>/dev/null)" = "first" ]
}
