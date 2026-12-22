#!/bin/bash
# Claude PreToolUse. Worker tools carry a top-level agent_id; --agent on a
# main session sets agent_type but does not make the main session a child.
# `coordinator-tools.sh question` (the Codex registration) runs the question gate only: the actor checks below need
# a per-call agent id, which Codex does not give.
IFS= read -r -d '' input || true
guard_dir="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
[ -d "${guard_dir}" ] || exit 0
session=$(jq -er '.session_id | strings | select(test("^[A-Za-z0-9][A-Za-z0-9._-]*\\z"))' <<< "${input}") || exit 0
marker="${guard_dir}/${session}"
# A missing marker is an unarmed session. A marker that exists but is empty, unreadable or not in the format
# `at run-guard arm` writes (marker_wellformed in lib/run-open.sh) fails closed: it reads as a coordinator and its
# kind=DONE status is not honoured, so truncating or overwriting the file cannot switch the fence off. Only a
# well-formed marker without the coordinator line is off, and only a well-formed one can be DONE.
[ -e "${marker}" ] || exit 0
. "$(dirname "${BASH_SOURCE[0]}")/lib/run-open.sh" 2>/dev/null || true
if type marker_wellformed >/dev/null 2>&1 && marker_wellformed "${marker}"; then
  # The request_user_input* names are Codex's question tools, seen in its session logs. Unverified on a live Codex
  # session: nothing here confirms that Codex fires PreToolUse for them.
  # No stop in an authorised run: in any armed, well-formed, not-DONE session (coordinator or not) the question is parked,
  # not asked, while unblocked guarded work is open (unblocked_work). Subagents cannot ask the owner anyway. Any doubt
  # (marker not well-formed, the lib missing, nothing unblocked) allows it: this never wedges a session.
  if ! grep -Fxq 'kind=DONE' "${marker}.status" 2>/dev/null && ! jq -e '.agent_id | strings | length > 0' <<< "${input}" >/dev/null \
    && jq -e '.tool_name | IN("AskUserQuestion", "request_user_input", "request_user_input_async")' <<< "${input}" >/dev/null && type unblocked_work >/dev/null 2>&1 && unblocked_work "${marker}"; then
    echo "Do not ask now: guarded work that does not need the owner is still open. Park the question: write \`Note: parked: owner-only: <the question, with the option you recommend>\` in state.md, keep \`Needs you: <the question, one line>\` just above your \`Run:\` line in every status, and continue with the unblocked work. Rule it yourself (log a \`Ruling:\` line) only for a review cap or a fix-or-defer question; baseline acceptance, merges and evidence loss stay the owner's and parked. Ask with agents-core:ask only once nothing unblocked is left." >&2
    exit 2
  fi
  [ "${1:-}" = question ] && exit 0
  grep -Fxq $'meta\tcoordinator\ton' "${marker}" || exit 0
  grep -Fxq 'kind=DONE' "${marker}.status" 2>/dev/null && exit 0
  # A standalone plan (state lines only) whose every state file has a current plan receipt is closed, before the Stop.
  if ! grep -q $'^task\t' "${marker}"; then
    closed=""
    while IFS= read -r sf; do python3 -I "$(dirname "${BASH_SOURCE[0]}")/../lib/plan_receipt.py" "${sf}" 2>/dev/null && closed=1 || { closed=""; break; }; done < <(sed -n $'s/^state\t//p' "${marker}")
    [ -n "${closed}" ] && exit 0
  fi
fi
[ "${1:-}" = question ] && exit 0
jq -e '.agent_id | strings | length > 0' <<< "${input}" >/dev/null && exit 0

# The coordinator's own files. A path is resolved through symlinks first, so a link out of a zone is judged by its
# target; `..` is refused, since a tool may collapse it before it follows links.
resolve() { [[ "$1" == /* && "$1/" != */../* ]] && realpath -m -- "$1" 2>/dev/null; }
under() { [[ "$1" == "$2" || "$1" == "$2"/* ]]; }
# zone <dir>: the directory resolved. One that is itself a link is no zone: the link would move the fence.
zone() { [[ ! -L "$1" ]] && realpath -m -- "$1" 2>/dev/null; }
# in_repo <resolved path>: 0 inside the session's checkout or a linked worktree of it, 1 outside, 2 cannot tell. A
# caller that needs "outside" tests for 1. The top level is asked too: in a submodule or a --separate-git-dir checkout
# `worktree list` names the git directory, not the checkout.
in_repo() {
  local cwd list top line tree
  cwd=$(jq -er '.cwd | strings' <<< "${input}" 2>/dev/null) || return 1  # no session directory, so no checkout
  list=$(git -C "${cwd}" worktree list --porcelain 2>/dev/null) || return 2
  top=$(git -C "${cwd}" rev-parse --show-toplevel 2>/dev/null) && list+=$'\n'"worktree ${top}"
  while IFS= read -r line; do
    [[ "${line}" == 'worktree '* ]] && tree=$(realpath -m -- "${line#worktree }") && under "$1" "${tree}" && return 0
  done <<< "${list}"
  return 1
}
# in_memory <resolved path>: the session's memory directory, beside its transcript; a linked worktree shares the
# main checkout's. A memory directory inside the repository is no zone: a write there would change the repository.
in_memory() {
  local transcript common slug
  transcript=$(jq -er '.transcript_path | strings' <<< "${input}" 2>/dev/null) && [[ "${transcript}" == /*/projects/*/*.jsonl ]] || return 1
  memory_zone "$1" "${transcript%/*}/memory" && return 0
  common=$(jq -er '.cwd | strings' <<< "${input}" 2>/dev/null) \
    && common=$(git -C "${common}" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && [[ "${common}" == */.git ]] || return 1
  slug="${common%/.git}"
  memory_zone "$1" "${transcript%/*/*}/${slug//[^A-Za-z0-9]/-}/memory"
}
memory_zone() {
  local dir
  dir=$(zone "$2") || return 1
  in_repo "${dir}"; [ $? -eq 1 ] && under "$1" "${dir}"
}
# in_run_dir <resolved path>: a `_runs/<ID>/` directory of the session's repository, named by a task or state line in
# this session's marker (`at run-guard arm` takes any state file, so the line alone does not make it the run's)
in_run_dir() {
  local kind a b dir
  while IFS=$'\t' read -r kind a b; do
    case "${kind}" in
      task) dir="${a}/docs/tasks_manager/_runs/${b}" ;;
      state) dir="${a%/*}" ;;
      *) continue ;;
    esac
    [[ "${dir%/*}" == */_runs ]] && dir=$(zone "${dir}") && [[ "${dir%/*}" == */_runs ]] && in_repo "${dir}" && under "$1" "${dir}" && return 0
  done < "${marker}"
  return 1
}
# is_task_output <path as asked>: a background task's output file (`.../tasks/<id>.output`, the harness's own record of
# a worker) outside the repository: a repository file of that name stays a worker's read. For a subagent the harness
# makes it a link to that agent's transcript under this session, so that target counts, through the link only.
is_task_output() {
  local name='/tasks/[A-Za-z0-9][A-Za-z0-9_-]*\.output$' real transcript own
  [[ "$1" =~ ${name} ]] && real=$(resolve "$1") || return 1
  in_repo "${real}"; [ $? -eq 1 ] || return 1
  [[ "${real}" =~ ${name} ]] && return 0
  transcript=$(jq -er '.transcript_path | strings' <<< "${input}" 2>/dev/null) && [[ "${transcript}" == /*/projects/*/*.jsonl ]] \
    && own=$(zone "${transcript%.jsonl}/subagents") && [[ "${real}" == "${own}"/agent-*.jsonl ]]
}

# reader_ok <source|filter> <program> <args>...: a read-only command with listed options only. A source reads at least
# one file, each the coordinator's own; a filter after a pipe reads its input and takes no file.
reader_ok() {
  local role="$1" prog="$2" w path has_e="" value="" operands=()
  shift 2
  case "${prog}" in head|tail|wc|grep) ;; cat|ls) [ "${role}" = source ] || return 1 ;; *) return 1 ;; esac
  for w in "$@"; do
    if [ -n "${value}" ]; then
      [[ "${value}" == pattern || "${w}" =~ ^\+?[0-9]+$ ]] || return 1
      value=""
    elif [[ "${w}" == -* ]]; then
      case "${prog}" in
        head|tail) if [[ "${w}" =~ ^-[nc]$ ]]; then value=number; else [[ "${w}" =~ ^-([nc]?[0-9]+|[qv])$ ]] || return 1; fi ;;
        wc) [[ "${w}" =~ ^-[lwcm]+$ ]] || return 1 ;;
        cat) [[ "${w}" == -n ]] || return 1 ;;
        ls) [[ "${w}" =~ ^-[1alhtrS]+$ ]] || return 1 ;;
        grep) if [[ "${w}" =~ ^-[ABCm]$ ]]; then value=number
              elif [[ "${w}" == -e ]]; then value=pattern has_e=1
              else [[ "${w}" =~ ^-([ivEFnocwxqhHs]+|[ABCm][0-9]+)$ ]] || return 1; fi ;;
      esac
    else
      operands+=("${w}")
    fi
  done
  [ -z "${value}" ] || return 1
  # grep's first positional is the pattern only when no -e gave one, wherever that -e stands
  if [ "${prog}" = grep ] && [ -z "${has_e}" ]; then
    [ "${#operands[@]}" -gt 0 ] || return 1
    operands=("${operands[@]:1}")
  fi
  if [ "${role}" = filter ]; then [ "${#operands[@]}" -eq 0 ]; return; fi
  [ "${#operands[@]}" -gt 0 ] || return 1
  for w in "${operands[@]}"; do
    is_task_output "${w}" || { path=$(resolve "${w}") && { in_memory "${path}" || in_run_dir "${path}"; }; } || return 1
  done
}
# date_ok <args>...: print the time. Setting the clock (-s, a bare positional) and reading a file (-f, -r) are not listed.
date_ok() {
  local w
  for w in "$@"; do [[ "${w}" =~ ^(\+.*|-u|--utc|-R|-I[a-z]*|--iso-8601(=[a-z]+)?)$ ]] || return 1; done
}

tool=$(jq -r '.tool_name // ""' <<< "${input}")
case "${tool}" in
  Agent|Task|SendMessage|ListAgents|ToolSearch|TaskCreate|TaskList|TaskGet|TaskUpdate|TaskOutput|TaskStop|TodoWrite|TeamCreate|TeamDelete|CronCreate|CronDelete|CronList|ScheduleWakeup|Sleep)
    exit 0 ;;
  AskUserQuestion|request_user_input|request_user_input_async) exit 0 ;;
  Monitor)
    echo "Monitor runs a shell command. Wait for the worker's completion notification or use TaskOutput for its tracked task. Delegate any repository check to a scoped worker." >&2
    exit 2 ;;
  Skill)
    # On resume the coordinator can reload its router, which reads its args as
    # task text, and the coordination skills that router sends it to: these are
    # prose only. Other skills may run commands while loading.
    jq -e '.tool_input | type == "object"
      and (.skill | IN("agents-core:execute-plan", "agents-core:execute-parallel", "agents-core:unattended-run",
        "agents-core:ask", "agents-core:subagent-protocol", "agents-core:git-discipline", "agents-core:colloquium"))
      and ((keys - ["skill", "args"]) | length == 0)
      and (if has("args") then (.args | type == "string") else true end)' <<< "${input}" >/dev/null && exit 0
    echo "This execute-task session is the coordinator: it loads only its coordination skills (agents-core:execute-plan, execute-parallel, unattended-run, ask, subagent-protocol, git-discipline, colloquium). Read any other agents-core skill as a file (its SKILL.md and references/*.md are readable), or dispatch a worker that loads it." >&2
    exit 2
    ;;
  Bash)
    # The coordinator manages the run with `at`: any one `at` command; also `date` and a read of its own files. One
    # command only: no newline and none of the characters that chain, substitute or redirect, so nothing else rides
    # along, except `2>&1` and a pipe into head, tail, grep or wc. Quoted text may hold spaces.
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
    re_dup="^2>&1([${sp}|].*)?\$" re_end="^[${sp}|]"
    rest="${cmd}" ok=1 words=() kinds=()
    [[ "${cmd}" == *$'\n'* ]] && ok=""
    while [ -n "${ok}" ]; do
      [[ "${rest}" =~ ^[${sp}]*(.*)$ ]] && rest="${BASH_REMATCH[1]}"
      [ -n "${rest}" ] || break
      if [[ "${rest}" =~ ${re_dup} ]]; then rest="${BASH_REMATCH[1]}"; continue; fi
      if [[ "${rest}" == '|'* ]]; then words+=('|'); kinds+=(s); rest="${rest:1}"; continue; fi
      if [[ "${rest}" =~ ${re_plain} ]]; then kinds+=(p)
      elif [[ "${rest}" =~ ${re_sq} || "${rest}" =~ ${re_dq} ]]; then kinds+=(q)
      else ok=""; break; fi
      words+=("${BASH_REMATCH[1]}"); rest="${BASH_REMATCH[2]}"
      [[ -z "${rest}" || "${rest}" =~ ${re_end} ]] || ok=""
    done
    n=${#words[@]}
    # A quoted word is never an option: the option rules below read plain words, and the shell strips the quotes
    # before argparse sees `'--allow-claude-files'`.
    # A plain word starting with `#` begins a shell comment: the shell drops it and what follows, so refuse it.
    for ((i = 0; i < n; i++)); do
      [[ "${kinds[i]}" == q && "${words[i]}" == -* ]] && ok=""
      [[ "${kinds[i]}" == p && "${words[i]}" == '#'* ]] && ok=""
    done
    # Check each filter after a pipe, then keep the first command for the rules below. An empty one (`||`) is refused.
    first=${n} end=${n}
    for ((i = n - 1; i >= 0; i--)); do
      [ "${kinds[i]}" = s ] || continue
      { [ $((i + 1)) -lt "${end}" ] && [ "${kinds[i+1]}" = p ] && reader_ok filter "${words[@]:i+1:end-i-1}"; } || ok=""
      end=${i} first=${i}
    done
    words=("${words[@]:0:first}") kinds=("${kinds[@]:0:first}") n=${first}
    [[ "${n}" -ge 1 && "${kinds[0]}" == p ]] || ok=""
    if [ -n "${ok}" ] && [ "${words[0]}" != at ]; then
      if [ "${words[0]}" = date ]; then date_ok "${words[@]:1}" && exit 0
      else reader_ok source "${words[@]}" && exit 0; fi
      ok=""
    fi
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
    # More refusals, each on plain words so `--opt=value` and argparse's shortened options (`--allow-c`, `--al`) match:
    # `at bootstrap|init|migrate` and `at update` without --check install plugins or rewrite the checkout (`migrate --commit` commits with -n);
    # `at sup land --allow-claude-files` is the owner's; `at run-guard ... --session ID` edits another session's
    # marker; `at addon|peer|dispatch enable|disable` change settings or the push gate; `at review-policy --record` writes
    # review evidence; `at sup --repo|--hub` retargets the landing; `at sup preflight --checkout|--revision` runs the owner's readiness check from a revision picked here (the documented use is the operator's); `at reserve --root` and `at explore --root|--dir` write into a directory the caller picks.
    if [ -n "${ok}" ] && [ "${n}" -ge 2 ]; then
      [[ "${words[1]}" =~ ^(bootstrap|init|migrate)$ ]] && ok=""
      # `at check` runs the commands of the checkout's `.agents/checks.json`: a worker's job, like any test run
      [ "${words[1]}" = check ] && ok=""
      # `at worktrees prune --yes` removes worktrees: a worker's job on the owner's word
      [ "${words[1]}" = worktrees ] && ok=""
      # `at update --check` only reports; any other `at update` installs
      if [ "${words[1]}" = update ]; then
        chk=""
        for ((i = 2; i < n; i++)); do [[ "${kinds[i]}" == p && "${words[i]}" == --check ]] && chk=1; done
        [ -n "${chk}" ] || ok=""
      fi
      allow="" land="" pre="" pick=""
      for ((i = 2; i < n; i++)); do
        [ "${words[i]}" = land ] && land=1  # any position: `at sup --profile p land ...` is the same command
        [ "${words[i]}" = preflight ] && pre=1
        # `at pr ready` merges the base, runs the checks and pushes: a worker's job
        [[ "${words[1]}" == pr && "${words[i]}" == ready ]] && ok=""
        # a quoted verb is the same verb: the shell strips the quotes
        [[ "${words[1]}" =~ ^(addon|peer|dispatch)$ && ( "${words[i]}" == enable || "${words[i]}" == disable ) ]] && ok=""
        [ "${kinds[i]}" = p ] || continue
        w="${words[i]}"
        case "${words[1]}" in
          sup) [[ "${w}" == --a* ]] && allow=1
               # `--repo`/`--hub` (any prefix of 3+ characters, `=` form too) point `at sup` at another repository
               o="${w%%=*}"; [[ "${#o}" -ge 3 && ( "--repo" == "${o}"* || "--hub" == "${o}"* ) ]] && ok=""
               # `at sup preflight --checkout|--revision` runs the owner's readiness script from a worktree and revision picked here
               [[ "${#o}" -ge 3 && ( "--checkout" == "${o}"* || "--revision" == "${o}"* ) ]] && pick=1 ;;
          run-guard) [[ "${w}" == --s* ]] && ok="" ;;
          # `take --serve` and `resources --health` run a command from the checkout's `.agents/resources.json`
          lease) o="${w%%=*}"
                 [[ "${words[2]-}" == take && "${#o}" -ge 3 && "--serve" == "${o}"* ]] && ok=""
                 [[ "${words[2]-}" == resources && "${#o}" -ge 3 && "--health" == "${o}"* ]] && ok="" ;;
          reserve) [[ "${w}" == --r* ]] && ok="" ;;
          explore) [[ "${w}" == --r* || "${w}" == --d* ]] && ok="" ;;
          # `enable|disable` edit settings files or `.git/config` (the required-peer push gate); `--rec*` writes review
          # evidence, which is the execution worker's. Any position: the verb is the first positional word.
          review-policy) [[ "${w}" == --rec* ]] && ok="" ;;
        esac
      done
      [ -n "${allow}" ] && [ -n "${land}" ] && ok=""
      [ -n "${pick}" ] && [ -n "${pre}" ] && ok=""
    fi
    [ -n "${ok}" ] && exit 0
    echo "The coordinator runs \`at\` commands, \`date\` and reads of its own files (absolute paths in its memory or \`_runs/<ID>/\` directory, or a task output) itself; \`2>&1\` and a pipe into head, tail, grep or wc without a file may follow. One plain command per call (no ; | & \$ \` < > ( ) { } * ? [ ] or newline outside quotes; a quote only around a whole word; the verb unquoted; not \`at lease run\`, \`at lease take --serve\`, \`at lease resources --health\`, \`at task run\`, \`at worktrees\`, \`at job run\` \`at task phase\` with \`--check\`, \`at run-guard disarm\`, \`at bootstrap|init|migrate\`, \`at check\`, \`at pr ready\`, \`at update\` without --check, \`at sup land --allow-claude-files\`, \`at sup preflight --checkout|--revision\`, \`at addon|peer|dispatch enable|disable\`, \`at review-policy --record\`, or a quoted word starting with \`-\`, or a \`--session\`, \`--root\`, \`--dir\`, \`--repo\` or \`--hub\` option on run-guard, reserve, explore or sup). Dispatch other repository commands, edits, tests and commits to a scoped worker." >&2
    exit 2 ;;
  Read)
    # A coordinator can consult the installed plugin's own skill instructions, its memory, its run directory and a
    # background task's output file. Resolve symlinks before deciding whether this is a repository read.
    path=$(jq -er '.tool_input.file_path | strings' <<< "${input}") || path=""
    skills=$(cd "$(dirname "${BASH_SOURCE[0]}")/../skills" && pwd -P)
    if [ -n "${path}" ] && [ -n "${skills}" ]; then
      real=$(realpath -- "${path}" 2>/dev/null) || real=""
      case "${real}" in "${skills}"/*/SKILL.md|"${skills}"/*/references/*.md) exit 0 ;; esac
      is_task_output "${path}" && exit 0
      path=$(resolve "${path}") && { in_memory "${path}" || in_run_dir "${path}"; } && exit 0
    fi ;;
  Write|Edit|MultiEdit)
    path=$(jq -er '.tool_input.file_path | strings' <<< "${input}") && path=$(resolve "${path}") && in_memory "${path}" && exit 0 ;;
esac
echo "This execute-task session is the coordinator. Dispatch repository reads, commands, edits, tests and authorized commits to a scoped worker. Use an execution worker for bookkeeping and closeout." >&2
exit 2
