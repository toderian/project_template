#!/bin/bash
# UserPromptSubmit hook (Claude Code and Codex): records an owner grant typed as a whole prompt.
#
#   allow merge <TASK-ID|pack NAME>
#   revoke merge <TASK-ID|pack NAME>
#   autonomy <strict|decide|full> <TASK-ID|pack NAME|profile NAME>
#
# lib/grants.py (from_prompt) records only a prompt made of these phrases alone, one per line, with no `<` (no
# notification or teammate wrapper), outside sessions started by the supervisor or the watchdog
# (AGENTS_NO_OWNER_INPUT, AGENTS_SUPERVISOR, AGENTS_SUP_TASK) and headless `claude -p` sessions
# (CLAUDE_CODE_ENTRYPOINT sdk-*), for scopes of the payload cwd's repo.
# A plain owner yes ("yes", "go ahead", ...) after a parked push or merge becomes the one-use yes of an `ask` git rule.
# A yes that names the parked branch or tag ("yes, push 1.28.0") also counts after an unrelated prompt; a bare yes then
# only returns an additionalContext line telling the agent to issue the push again.
# Each recorded grant is shown to the owner as a systemMessage and sent through `at notify` (title `Run GRANT: …`,
# once per distinct set of recorded lines and session), so a forged one is seen at once. The authenticated path is
# the owner's own `! at grant …`.
#
# Fails open: no jq, no python3, a bad payload or an unwritable store records nothing, prints nothing, exits 0.

IFS= read -r -d '' INPUT || true  # read first: an unread payload breaks the writer's pipe
command -v jq >/dev/null || exit 0
command -v python3 >/dev/null || exit 0
PROMPT=$(printf '%s' "${INPUT}" | jq -r '.prompt // ""' 2>/dev/null) || exit 0
SESSION=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' 2>/dev/null | tr -cd 'A-Za-z0-9._-')
# a pending question or a recorded yes of the `ask` git rules (hooks/block-dangerous-git.sh) in this session: every prompt
# reaches python, which turns a plain yes into a one-use yes and drops an entry on any other prompt
GR="${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/grants/git-rules"
case "${PROMPT}" in *[Aa][Ll][Ll][Oo][Ww]*|*[Rr][Ee][Vv][Oo][Kk][Ee]*|*[Aa][Uu][Tt][Oo][Nn][Oo][Mm][Yy]*|*[Dd][Ee][Cc][Ii][Dd][Ee]*) ;; *) [ -n "${SESSION}" ] && { [ -f "${GR}/pending/${SESSION}.json" ] || [ -f "${GR}/yes/${SESSION}.json" ]; } || exit 0 ;; esac
CWD=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""' 2>/dev/null) || exit 0
[ -d "${CWD}" ] || exit 0
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)" || exit 0
T=(); command -v timeout >/dev/null && T=(timeout 5)
# -I: nothing from the environment or the cwd is imported. It also drops the script's directory, which holds the
# modules grants.py imports, so that one directory is put back.
RUN='import sys; sys.path[:] = [p for p in sys.path if p]; del sys.argv[0]; sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import runpy; runpy.run_path(sys.argv[0], run_name="__main__")'
OUT=$(printf '%s' "${PROMPT}" | "${T[@]}" python3 -I -c "${RUN}" "${HERE}/../lib/grants.py" prompt "${CWD}" "${SESSION}" 2>/dev/null) || exit 0
[ -n "${OUT}" ] || exit 0
case "${OUT}" in "Parked: "*) jq -cn --arg m "${OUT}" '{hookSpecificOutput: {hookEventName: "UserPromptSubmit", additionalContext: $m}}' 2>/dev/null; exit 0 ;; esac
jq -cn --arg m "${OUT}" '{systemMessage: $m}' 2>/dev/null || exit 0

case "${OUT}" in "Recorded: one-use yes"*) exit 0 ;; esac  # the owner just typed it: no notification
# The owner's notification, sent the way hooks/run-guard.sh's notify_owner does: detached, every fd redirected,
# never waited on; the event key (a hash of the recorded lines) sends the same grant once per session.
AT="${HERE}/../bin/at"
[ -x "${AT}" ] || exit 0
EVENT=(); [ -n "${SESSION}" ] && EVENT=(--event "grant-$(printf '%s' "${OUT}" | cksum | cut -d' ' -f1)" --session "${SESSION}")
( cd "${CWD}" 2>/dev/null  # where `git config agents.notifyCommand` is read
  printf 'grant: %s\nrepo: %s\n' "${OUT}" "${CWD}" | "${AT}" notify "$(printf 'Run GRANT: %s' "${OUT}" | tr '\n' ' ' | cut -c1-200)" \
    "${EVENT[@]}" >/dev/null 2>&1 & ) >/dev/null 2>&1
exit 0
