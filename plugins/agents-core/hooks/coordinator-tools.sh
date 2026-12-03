#!/bin/bash
# Claude PreToolUse. Worker tools carry a top-level agent_id; --agent on a
# main session sets agent_type but does not make the main session a child.
IFS= read -r -d '' input || true
guard_dir="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
[ -d "${guard_dir}" ] || exit 0
session=$(jq -er '.session_id | strings | select(test("^[A-Za-z0-9][A-Za-z0-9._-]*\\z"))' <<< "${input}") || exit 0
marker="${guard_dir}/${session}"
[ -f "${marker}" ] && grep -Fxq $'meta\tcoordinator\ton' "${marker}" || exit 0
grep -Fxq 'kind=DONE' "${marker}.status" 2>/dev/null && exit 0
jq -e '.agent_id | strings | length > 0' <<< "${input}" >/dev/null && exit 0

tool=$(jq -r '.tool_name // ""' <<< "${input}")
case "${tool}" in
  Agent|Task|SendMessage|AskUserQuestion|ToolSearch|TaskCreate|TaskList|TaskGet|TaskUpdate|TaskOutput|TaskStop|TodoWrite|TeamCreate|TeamDelete|CronCreate|CronDelete|CronList|ScheduleWakeup|Sleep)
    exit 0 ;;
  Monitor)
    echo "Monitor runs a shell command. Wait for the worker's completion notification or use TaskOutput for its tracked task. Delegate any repository check to a scoped worker." >&2
    exit 2 ;;
  Skill)
    # On resume the coordinator can reload this router, which reads its args as
    # task text. Other skills may run commands while loading.
    jq -e '.tool_input | type == "object" and .skill == "agents-core:execute-plan"
      and ((keys - ["skill", "args"]) | length == 0)
      and (if has("args") then (.args | type == "string") else true end)' <<< "${input}" >/dev/null && exit 0
    ;;
  Bash)
    # Read-only supervisor status: `at sup status|queue|level|inbox` with plain word arguments (no shell syntax can
    # pass the character class), never `inbox --ack`, which closes an entry.
    cmd=$(jq -er '.tool_input.command | strings' <<< "${input}") || cmd=""
    sup_read='^ *at +sup +(status|queue|level|inbox)( +[A-Za-z0-9._/=@+-]+)* *$'  # spaces only: no newline passes
    if [[ "${cmd}" =~ ${sup_read} && ! "${cmd}" =~ (^| )--ack(=| |$) ]]; then
      exit 0
    fi ;;
  Read)
    # A coordinator can consult the installed plugin's own skill instructions, and a background task's output file
    # (`.../tasks/<id>.output`, the harness's own record of a worker). Resolve symlinks before deciding whether this is
    # a repository read.
    path=$(jq -er '.tool_input.file_path | strings' <<< "${input}") || path=""
    skills=$(cd "$(dirname "${BASH_SOURCE[0]}")/../skills" && pwd -P)
    if [ -n "${path}" ] && [ -n "${skills}" ]; then
      path=$(realpath -- "${path}" 2>/dev/null) || path=""
      case "${path}" in "${skills}"/*/SKILL.md|"${skills}"/*/references/*.md) exit 0 ;; esac
      # a task output outside the session's checkout (a repository file of that name stays a worker's read)
      root=$(jq -er '.cwd | strings' <<< "${input}" 2>/dev/null) && root=$(git -C "${root}" rev-parse --show-toplevel 2>/dev/null) \
        && root=$(realpath -- "${root}" 2>/dev/null) || root=""
      case "${path}" in
        "${root:-/nonexistent}"/*) ;;
        /*/tasks/[A-Za-z0-9]*.output) exit 0 ;;
      esac
    fi ;;
esac
echo "This execute-task session is the coordinator. Dispatch repository reads, commands, edits, tests and authorized commits to a scoped worker. Use an execution worker for bookkeeping and closeout." >&2
exit 2
