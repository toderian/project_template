#!/bin/bash
# Claude PreToolUse. Worker tools carry a top-level agent_id; --agent on a
# main session sets agent_type but does not make the main session a child.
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
  # No stop in an authorised run: in any armed, well-formed, not-DONE session (coordinator or not) the question is parked,
  # not asked, while unblocked guarded work is open (unblocked_work). Subagents cannot ask the owner anyway. Any doubt
  # (marker not well-formed, the lib missing, nothing unblocked) allows it: this never wedges a session.
  if ! grep -Fxq 'kind=DONE' "${marker}.status" 2>/dev/null && ! jq -e '.agent_id | strings | length > 0' <<< "${input}" >/dev/null \
    && [ "$(jq -r '.tool_name // ""' <<< "${input}")" = AskUserQuestion ] && type unblocked_work >/dev/null 2>&1 && unblocked_work "${marker}"; then
    echo "Do not ask now: guarded work that does not need the owner is still open. Park the question: write \`Note: parked: owner-only: <the question, with the option you recommend>\` in state.md, keep \`Needs you: <the question, one line>\` just above your \`Run:\` line in every status, and continue with the unblocked work. Rule it yourself (log a \`Ruling:\` line) only for a review cap or a fix-or-defer question; baseline acceptance, merges and evidence loss stay the owner's and parked. Ask with agents-core:ask only once nothing unblocked is left." >&2
    exit 2
  fi
  grep -Fxq $'meta\tcoordinator\ton' "${marker}" || exit 0
  grep -Fxq 'kind=DONE' "${marker}.status" 2>/dev/null && exit 0
  # A standalone plan (state lines only) whose every state file has a current plan receipt is closed, before the Stop.
  if ! grep -q $'^task\t' "${marker}"; then
    closed=""
    while IFS= read -r sf; do python3 "$(dirname "${BASH_SOURCE[0]}")/../lib/plan_receipt.py" "${sf}" 2>/dev/null && closed=1 || { closed=""; break; }; done < <(sed -n $'s/^state\t//p' "${marker}")
    [ -n "${closed}" ] && exit 0
  fi
fi
jq -e '.agent_id | strings | length > 0' <<< "${input}" >/dev/null && exit 0

tool=$(jq -r '.tool_name // ""' <<< "${input}")
case "${tool}" in
  Agent|Task|SendMessage|ListAgents|ToolSearch|TaskCreate|TaskList|TaskGet|TaskUpdate|TaskOutput|TaskStop|TodoWrite|TeamCreate|TeamDelete|CronCreate|CronDelete|CronList|ScheduleWakeup|Sleep)
    exit 0 ;;
  AskUserQuestion) exit 0 ;;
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
    # A quoted word is never an option: the option rules below read plain words, and the shell strips the quotes
    # before argparse sees `'--allow-claude-files'`.
    for ((i = 0; i < n; i++)); do [[ "${kinds[i]}" == q && "${words[i]}" == -* ]] && ok=""; done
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
    echo "The coordinator runs \`at\` commands itself, one plain command per call (no ; | & \$ \` < > ( ) { } * ? [ ] or newline outside quotes; a quote only around a whole word; the verb unquoted; not \`at lease run\`, \`at task run\`, \`at worktrees\`, \`at job run\` \`at task phase\` with \`--check\`, \`at run-guard disarm\`, \`at bootstrap|init|migrate\`, \`at check\`, \`at update\` without --check, \`at sup land --allow-claude-files\`, \`at sup preflight --checkout|--revision\`, \`at addon|peer|dispatch enable|disable\`, \`at review-policy --record\`, or a quoted word starting with \`-\`, or a \`--session\`, \`--root\`, \`--dir\`, \`--repo\` or \`--hub\` option on run-guard, reserve, explore or sup). Dispatch other repository commands, edits, tests and commits to a scoped worker." >&2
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
