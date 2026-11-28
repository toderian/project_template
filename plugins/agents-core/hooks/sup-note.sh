#!/bin/bash
# PostToolUse hook (Bash): delivers the supervisor's budget notes to a supervised worker during its turn.
# A worker reads its inbox only when woken, so a note the watcher adds mid-turn (context budget, token budget) would
# wait for the next park. The watcher (lib/sup_watch.py) also writes the note text to
#   ${AGENTS_SUP_DIR:-${XDG_STATE_HOME:-~/.local/state}/agents-template/sup}/<AGENTS_SUPERVISOR>/notes/<AGENTS_SUP_TASK>
# and this hook prints it once as additionalContext, then renames it to <file>.delivered.
# Common case (not a worker, or no note): one stat, no output, exit 0. Never blocks: every failure is exit 0.

IFS= read -r -d '' _ || true  # read the payload first: an unread payload breaks the writer's pipe
[ -n "${AGENTS_SUPERVISOR:-}" ] && [ -n "${AGENTS_SUP_TASK:-}" ] || exit 0
case "${AGENTS_SUPERVISOR}${AGENTS_SUP_TASK}" in *[!A-Za-z0-9-]*) exit 0 ;; esac  # names only, never a path
NOTE="${AGENTS_SUP_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/sup}/${AGENTS_SUPERVISOR}/notes/${AGENTS_SUP_TASK}"
[ -f "${NOTE}" ] || exit 0
command -v jq >/dev/null || exit 0
TAKEN="${NOTE}.taking.$$"
mv -f "${NOTE}" "${TAKEN}" 2>/dev/null || exit 0  # the rename is the claim: a second hook finds nothing
TEXT=$(head -c 4000 "${TAKEN}" 2>/dev/null)
mv -f "${TAKEN}" "${NOTE}.delivered" 2>/dev/null || rm -f "${TAKEN}"
[ -n "${TEXT}" ] || exit 0
jq -cn --arg t "Note from your supervisor (also in at sup inbox): ${TEXT}" \
  '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $t}}'
exit 0
