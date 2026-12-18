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
# The plugin ships a default resource, `suite` (full test suites and heavy builds; patterns in lib/lease.py). It is
# never leased automatically: a matching command that does not run as `at lease run suite --wait 60 -- <command>`
# is refused, and the refusal names that command (an entry with `"wrap": true` works the same). A repo or host entry
# named `suite` replaces it; `{"suite": null}` turns it off. Unbounded workers (`-n auto`, `--maxWorkers=100%`) are
# refused while the default is in force, also inside the wrapped command.
#
# Fails open: no jq, a supervised session (`at sup need` owns its resources), an unreadable payload or any
# `at` failure exits 0. Cost: one jq call, and `at` only when a list exists or the command has a word the default `suite` patterns use (test, check, build, package, install, assemble).

IFS= read -r -d '' INPUT || true  # read first, with a builtin: an unread payload breaks the writer's pipe
[ -z "${AGENTS_SUPERVISOR:-}" ] || exit 0
case "${INPUT}" in *'"command"'*) ;; *) exit 0 ;; esac
command -v jq >/dev/null 2>&1 || exit 0
{ IFS= read -r -d '' D; IFS= read -r -d '' C; } < <(printf '%s' "${INPUT}" | jq -j '(.cwd // ""), "\u0000", (.tool_input.command // ""), "\u0000"' 2>/dev/null)
FOUND=
[ -f "${XDG_CONFIG_HOME:-${HOME}/.config}/agents-template/resources.json" ] && FOUND=1
if [ -z "${FOUND}" ]; then
  case "${D}" in /*) ;; *) D="${PWD}" ;; esac
  while :; do
    [ -f "${D}/.agents/resources.json" ] && FOUND=1 && break
    [ -z "${D}" ] || [ "${D}" = / ] && break
    D="${D%/*}"
  done
fi
# No list: only the built-in `suite` can match, so a command without one of its words never reaches `at`.
if [ -z "${FOUND}" ]; then
  case "${C}" in *test*|*jest*|*check*|*build*|*package*|*install*|*assemble*) ;; *) exit 0 ;; esac
fi
AT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" 2>/dev/null && pwd)/at"
[ -x "${AT}" ] || exit 0
# the guard bounds its own wait for the lease table (about 8 s, then it lets the command run): no `timeout` needed
MSG=$(printf '%s' "${INPUT}" | "${AT}" lease guard 2>&1 >/dev/null)
[ $? -eq 3 ] || exit 0
printf 'BLOCKED by the resource lease: a shared resource is in use by another session, a command must run through `at lease run`, or it needs capped workers.\n%s\n' "${MSG}" >&2
exit 2
