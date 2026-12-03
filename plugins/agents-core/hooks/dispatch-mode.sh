#!/bin/bash
# Dispatch-first mode (agents-core:dispatch-first): the main thread dispatches work to background subagents.
#
#   dispatch-mode.sh session   SessionStart, every source (startup, resume, clear, compact): when the mode is on, the
#                              rules below as additionalContext, so they survive a compaction or /clear.
#   dispatch-mode.sh prompt    UserPromptSubmit: `dispatch on` or `dispatch off` typed as the whole prompt sets this
#                              session's mode (confirmed by a systemMessage); every prompt resets the turn's call count.
#   dispatch-mode.sh tool      PreToolUse, Claude only (build.py drops it from hooks.codex.json: Codex sends no
#                              agent_id and its workers may share the parent's session id). Counts the main thread's
#                              direct work calls since the last prompt; the first call past BUDGET is refused once
#                              per owner turn with a nudge. The repeated call and every later one pass.
#
# Mode: the session file <state>/agents-template/dispatch/<session id> (`on` or `off`, written by the typed phrase)
# wins over the checkout default `git config --local agents.dispatch first` (`at dispatch enable`). Off otherwise.
# Does nothing inside a subagent (a top-level agent_id, as coordinator-tools.sh tells them apart), in sessions the
# owner does not type in (the env list grants.py NO_OWNER_ENV uses, plus topics and peers), in headless sessions
# (CLAUDE_CODE_ENTRYPOINT sdk-*), or while this session's run guard is armed (the coordinator guard is stricter).
# Fails open: no jq, a bad payload or an unwritable state dir prints nothing and exits 0.

BUDGET=6
EVENT="${1:-}"
IFS= read -r -d '' INPUT || true  # read first: an unread payload breaks the writer's pipe
for v in AGENTS_SUPERVISOR AGENTS_SUP_TASK AGENTS_SUP_TOPIC AGENTS_NO_OWNER_INPUT AT_PEER_DEPTH; do
  [ -n "${!v:-}" ] && exit 0
done
case "${CLAUDE_CODE_ENTRYPOINT:-}" in sdk*) exit 0 ;; esac
command -v jq >/dev/null 2>&1 || exit 0

FIELDS=$(printf '%s' "${INPUT}" | jq -r '[
  ((.session_id | strings | select(test("^[A-Za-z0-9][A-Za-z0-9._-]*\\z"))) // ""),
  (if (.agent_id | type) == "string" and (.agent_id | length) > 0 then "sub" else "" end),
  ((.tool_name | strings) // ""),
  ((.cwd | strings | select(test("[\\n\u001f]") | not)) // "")] | join("\u001f")' 2>/dev/null) || exit 0
IFS=$'\x1f' read -r SESSION SUB TOOL CWD <<< "${FIELDS}"
[ -n "${SESSION}" ] && [ -z "${SUB}" ] || exit 0

DIR="${AGENTS_DISPATCH_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/dispatch}"
GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
F="${DIR}/${SESSION}"

mode_on() {
  local s=""
  [ -f "${F}" ] && s=$(head -c 8 "${F}" 2>/dev/null)
  case "${s}" in on*) return 0 ;; off*) return 1 ;; esac
  [ -n "${CWD}" ] && [ -d "${CWD}" ] || return 1
  [ "$(git -C "${CWD}" config --local --get agents.dispatch 2>/dev/null)" = "first" ]
}
# armed: this session's run-guard marker exists and the run is not DONE (lib/run-open.sh run_guard_done)
armed() { [ -f "${GUARD_DIR}/${SESSION}" ] && ! grep -qx 'kind=DONE' "${GUARD_DIR}/${SESSION}.status" 2>/dev/null; }

RULES="dispatch-first is on for this session (agents-core:dispatch-first has the brief template and thread commands). \
It applies to the main thread that talks with the owner; a subagent ignores it and does its brief.
1. Dispatch work to background subagents by default: research, diagnosis, review, fixes, test runs, CI waits.
2. Work directly only when: the answer is already in context or needs at most 2 lookups; the step is fewer than about \
5 tool calls in a small context; a thread on the same files is already running (message that thread instead); the \
usage quota is near its limit.
3. Start every independent thread in one message. Each brief: goal, what is known and ruled out, files, done criteria, \
output shape. Long results go to .local/threads/<slug>.md.
4. After dispatching, end the turn and tell the owner what runs. Do not wait in the turn.
5. When a completion notice arrives, relay the result in a few lines with its path.
6. Threads cannot ask the owner. They return open questions in their result; ask them with agents-core:ask, then send \
the answer to the same thread.
7. One writer per file set. A second writer works in its own worktree.
On a client that does not start a new turn when a background thread finishes (Codex): dispatch in parallel, wait in \
the turn, and tell the owner the main thread is busy until the threads return.
On Claude Code a hook refuses the $((BUDGET + 1))th direct work call of an owner turn once; repeat the call if the work is \
under rule 2. The owner turns the mode off by typing: dispatch off"

case "${EVENT}" in
  session)
    mode_on && ! armed || exit 0
    jq -cn --arg t "${RULES}" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $t}}' 2>/dev/null
    ;;
  prompt)
    rm -f "${F}.count" "${F}.nudged" 2>/dev/null
    # The whole prompt, one line, no `<` (no notification or teammate wrapper), case and spacing free.
    PHRASE=$(printf '%s' "${INPUT}" | jq -r '.prompt | strings | select(length < 64 and (test("<") | not))
      | gsub("^\\s+|\\s+$"; "") | gsub("[ \\t]+"; " ") | ascii_downcase' 2>/dev/null)
    case "${PHRASE}" in
      "dispatch on"|"dispatch off")
        mkdir -p -m 700 "${DIR}" 2>/dev/null || exit 0
        find "${DIR}" -maxdepth 1 -type f -mtime +14 -delete 2>/dev/null  # files of sessions long gone
        printf '%s\n' "${PHRASE#dispatch }" > "${F}.tmp.$$" 2>/dev/null && mv -f "${F}.tmp.$$" "${F}" 2>/dev/null || exit 0
        if [ "${PHRASE}" = "dispatch on" ]; then
          jq -cn --arg t "${RULES}" '{systemMessage: "dispatch-first: on for this session",
            hookSpecificOutput: {hookEventName: "UserPromptSubmit", additionalContext: $t}}' 2>/dev/null
        else
          jq -cn '{systemMessage: "dispatch-first: off for this session",
            hookSpecificOutput: {hookEventName: "UserPromptSubmit",
              additionalContext: "dispatch-first is off for this session: the owner turned it off. Work directly again."}}' 2>/dev/null
        fi
        exit 0 ;;
    esac
    mode_on && ! armed || exit 0
    jq -cn '{hookSpecificOutput: {hookEventName: "UserPromptSubmit",
      additionalContext: "dispatch-first is on: dispatch work to background subagents and end the turn after dispatch (agents-core:dispatch-first)."}}' 2>/dev/null
    ;;
  tool)
    case "${TOOL}" in Bash|Read|Grep|Glob|Edit|MultiEdit|Write|NotebookEdit) ;; *) exit 0 ;; esac
    mode_on && ! armed || exit 0
    if [ "${TOOL}" = "Bash" ]; then
      # one plain `at` command (no shell operators, substitutions or newlines) is bookkeeping, not repository work
      CMD=$(printf '%s' "${INPUT}" | jq -r '.tool_input.command | strings' 2>/dev/null)
      AT_ONLY='^[[:space:]]*at[[:space:]]+[^;&|<>`$()'$'\n'']*$'
      [[ "${CMD}" =~ ${AT_ONLY} ]] && exit 0
    fi
    mkdir -p -m 700 "${DIR}" 2>/dev/null || exit 0
    # simplicity: parallel calls race on the count and may lose an increment; revisit if the nudge comes late
    N=$(head -c 12 "${F}.count" 2>/dev/null | tr -cd '0-9')
    N=$((10#${N:-0} + 1))
    printf '%s\n' "${N}" > "${F}.count" 2>/dev/null || exit 0
    [ "${N}" -gt "${BUDGET}" ] || exit 0
    ( set -o noclobber; : > "${F}.nudged" ) 2>/dev/null || exit 0  # O_EXCL: one refusal per owner turn
    echo "dispatch-first: ${BUDGET} direct calls this owner turn. Dispatch the rest to a background subagent with a brief \
(agents-core:dispatch-first), end the turn and tell the owner what runs. If this work is under the not-dispatch rules \
(answer nearly in hand, a few calls left), continue directly: repeat this call. This refusal happens once per owner turn." >&2
    exit 2
    ;;
esac
exit 0
