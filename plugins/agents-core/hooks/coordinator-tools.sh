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
    # The command is split into words here the way the shell will split it, in one pass from the left. A word is
    # plain (none of the characters that chain, substitute, redirect, escape or expand: braces and globs too, since
    # the shell would rewrite the word after this check) or one whole quoted text (single quotes; double quotes with
    # no $, ` or backslash). A quote that touches other text (`ru''n`, `r"u"n`) is refused: the shell would join it.
    # `at lease run -- <cmd>`, `at job run -- <cmd>` and `at task run` (`--check <cmd>`, `--driver-cmd`) run command
    # text the caller supplies, so they stay with a worker: the word after `at`, and the word after `lease`, `task`
    # or `job`, must be plain, start with a letter, and not be `run`. `at task phase start|commit` takes `--check <cmd>`
    # too: the coordinator may run them only without it (the checks then come from the task file). So after
    # `at task phase` no plain word may hold `--c`, and a quoted word is allowed only as the value right after
    # --summary, --why, --note or --fence, and may not start with a dash.
    sq="'" sp=$' \t'
    re_plain="^([^];|&\$\`<>()\\\\{}*?${sq}\"${sp}[]+)(.*)\$"
    re_sq="^${sq}([^${sq}]*)${sq}(.*)\$"
    re_dq="^\"([^\"\$\`\\\\]*)\"(.*)\$"
    rest="${cmd}" ok=1 words=() kinds=()
    [[ "${cmd}" == *$'\n'* ]] && ok=""
    while [ -n "${ok}" ]; do
      [[ "${rest}" =~ ^[${sp}]*(.*)$ ]] && rest="${BASH_REMATCH[1]}"
      [ -n "${rest}" ] || break
      if [[ "${rest}" =~ ${re_plain} ]]; then kinds+=(p)
      elif [[ "${rest}" =~ ${re_sq} || "${rest}" =~ ${re_dq} ]]; then kinds+=(q)
      else ok=""; break; fi
      words+=("${BASH_REMATCH[1]}"); rest="${BASH_REMATCH[2]}"
      [[ -z "${rest}" || "${rest}" =~ ^[${sp}] ]] || ok=""
    done
    n=${#words[@]}
    [[ "${n}" -ge 1 && "${kinds[0]}" == p && "${words[0]}" == at ]] || ok=""
    if [ -n "${ok}" ] && [ "${n}" -ge 2 ]; then
      [[ "${kinds[1]}" == p && "${words[1]}" =~ ^[a-z][a-z-]*$ ]] || ok=""
    fi
    if [ -n "${ok}" ] && [ "${n}" -ge 3 ] && [[ "${words[1]}" =~ ^(lease|task|job|run-guard)$ ]]; then
      [[ "${kinds[2]}" == p && "${words[2]}" =~ ^[a-z] && "${words[2]}" != run ]] || ok=""
      # `at run-guard disarm` removes this fence: it is the owner's, or an execution worker's at the owner's request
      [[ "${words[1]}" == run-guard && "${words[2]}" == disarm ]] && ok=""
    fi
    if [ -n "${ok}" ] && [ "${n}" -ge 3 ] && [ "${words[1]}" = task ] && [ "${words[2]}" = phase ]; then
      for ((i = 3; i < n; i++)); do
        if [ "${kinds[i]}" = p ]; then [[ "${words[i]}" == *--c* ]] && ok=""
        else [[ "${kinds[i-1]}" == p && "${words[i-1]}" =~ ^--(summary|why|note|fence)$ && "${words[i]}" != -* ]] || ok=""; fi
      done
    fi
    [ -n "${ok}" ] && exit 0
    echo "The coordinator runs \`at\` commands itself, one plain command per call (no ; | & \$ \` < > ( ) { } * ? [ ] or newline outside quotes; a quote only around a whole word; the verb unquoted; not \`at lease run\`, \`at task run\`, \`at job run\` \`at task phase\` with \`--check\`, or \`at run-guard disarm\`). Dispatch other repository commands, edits, tests and commits to a scoped worker." >&2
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
