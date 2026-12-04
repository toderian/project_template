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
    # The coordinator manages the run with `at`: any one `at` command. One command only: no newline and none of
    # the characters that chain, substitute or redirect, so nothing else rides along. Quoted text may hold spaces.
    cmd=$(jq -er '.tool_input.command | strings' <<< "${input}") || cmd=""
    # Quoted text is taken out before the check (single quotes whole; double quotes with no $, ` or backslash), so a
    # question or a reason may hold punctuation. `at lease run -- <cmd>`, `at job run -- <cmd>` and `at task run` (`--check <cmd>`,
    # `--driver-cmd`) run command text the caller supplies, so they stay with a worker. The verb is read from plain
    # words only: the word after `at`, and the word after `lease`, `task` or `job`, may not be quoted or start with a dash
    # (`at 'lease' run`, `at task -- run`). `at task phase start|commit` takes `--check <cmd>` too: the coordinator may
    # run them only without it (the checks then come from the task file), so any word starting `--c` after `phase` is refused, and so is a quote outside a flag value (below).
    bare=$(sed -E "s/'[^']*'/Q/g; s/\"[^\"\$\`\\\\]*\"/Q/g" <<< "${cmd}")
    at_cmd="^[[:blank:]]*at([[:blank:]]+[a-z][a-z-]*([[:blank:]]+[^;|&\$\`<>()\\\\'\"]+)?)?[[:blank:]]*\$"
    runs_other='^[[:blank:]]*at[[:blank:]]+(lease|task|job)[[:blank:]]+(run([[:blank:]]|$)|[^a-z])'
    # In `at task phase` a quoted word is allowed only as the value right after --summary, --why, --note or --fence;
    # any other quote could hide `--check` (`"--check"`, `--'c'heck`), so it is refused.
    phase_check='^[[:blank:]]*at[[:blank:]]+task[[:blank:]]+phase[[:blank:]]'
    phase_bad=""
    if [[ "${cmd}" =~ ${phase_check} ]]; then
      phase_text=$(sed -E "s/(--(summary|why|note|fence)[[:blank:]]+)('[^']*'|\"[^\"\$\`\\\\]*\")/\1Q/g" <<< "${cmd}")
      if [[ "${phase_text}" == *[\'\"]* || "${phase_text}" == *--c* ]]; then phase_bad=1; fi
    fi
    if [[ "${cmd}" != *$'\n'* && "${bare}" =~ ${at_cmd} && ! "${bare}" =~ ${runs_other} && -z "${phase_bad}" ]]; then
      exit 0
    fi
    echo "The coordinator runs \`at\` commands itself, one plain command per call (no ; | & \$ \` < > ( ) or newline outside quotes; the verb unquoted; not \`at lease run\`, \`at task run\`, \`at job run\` or \`at task phase\` with \`--check\`). Dispatch other repository commands, edits, tests and commits to a scoped worker." >&2
    exit 2 ;;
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
        /*/tasks/*.output)  # directly under a tasks/ directory: `*` in a case pattern also spans `/`
          [[ "${path##*/}" =~ ^[A-Za-z0-9][A-Za-z0-9_-]*\.output$ && "${path%/*}" == */tasks ]] && exit 0 ;;
      esac
    fi ;;
esac
echo "This execute-task session is the coordinator. Dispatch repository reads, commands, edits, tests and authorized commits to a scoped worker. Use an execution worker for bookkeeping and closeout." >&2
exit 2
