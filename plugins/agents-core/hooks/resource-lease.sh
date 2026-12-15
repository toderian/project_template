#!/bin/bash
# PreToolUse (Bash) hook: shared resources a repo or the host declares are used by one session at a time.
#
# `.agents/resources.json` (the nearest one at or above the session's working directory) and
# `${XDG_CONFIG_HOME:-~/.config}/agents-template/resources.json` name resources and the command patterns that use
# them:  {"rm1": {"what": "lab container", "match": ["docker (exec|restart|stop|cp)\\b.*\\brm01\\b"], "idle_minutes": 15}}
#
# A command that matches a resource gets its session an automatic lease (`at lease guard`): renewed by every later
# matching command, freed after `idle_minutes` without one. While another session holds the resource, or others
# queue for it, the command is refused (exit 2) with the holder, the queue and the `at lease ... --wait` line to
# queue with. A command that itself runs `at lease run|take <resource>` passes: the lease command decides.
#
# Fails open: no list, no jq, a supervised session (`at sup need` owns its resources), an unreadable payload or any
# `at` failure exits 0. Without a list the cost is one jq call.

IFS= read -r -d '' INPUT || true  # read first, with a builtin: an unread payload breaks the writer's pipe
[ -z "${AGENTS_SUPERVISOR:-}" ] || exit 0
case "${INPUT}" in *'"command"'*) ;; *) exit 0 ;; esac
FOUND=
[ -f "${XDG_CONFIG_HOME:-${HOME}/.config}/agents-template/resources.json" ] && FOUND=1
if [ -z "${FOUND}" ]; then
  command -v jq >/dev/null 2>&1 || exit 0
  D=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""' 2>/dev/null)
  case "${D}" in /*) ;; *) D="${PWD}" ;; esac
  while :; do
    [ -f "${D}/.agents/resources.json" ] && FOUND=1 && break
    [ -z "${D}" ] || [ "${D}" = / ] && break
    D="${D%/*}"
  done
fi
[ -n "${FOUND}" ] || exit 0
AT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" 2>/dev/null && pwd)/at"
[ -x "${AT}" ] || exit 0
T=()
command -v timeout >/dev/null 2>&1 && T=(timeout 10)
MSG=$(printf '%s' "${INPUT}" | "${T[@]}" "${AT}" lease guard 2>&1 >/dev/null)
[ $? -eq 3 ] || exit 0
printf 'BLOCKED: a shared resource is in use by another session.\n%s\n' "${MSG}" >&2
exit 2
