#!/bin/bash
# Shared by run-guard.sh and run-guard-remind.sh: what is still open in a run-guard marker.
# Marker lines: `task<TAB><repo root><TAB><TASK-ID>`, `state<TAB><path to state.md>`, and
# `meta<TAB>key<TAB>value` (ignored here). Source this file; it defines functions only.

# marker_wellformed <marker>: true for a marker in the format `at run-guard arm` writes: a regular file, not empty,
# every line a `task`, `state` or `meta` line TAB-separated, no CR or NUL. An emptied or overwritten marker is not: the
# coordinator fence reads it as ON and the Stop hook never marks it DONE. lib/at.py marker_wellformed mirrors this.
marker_wellformed() {
  local f="$1" tab=$'\t' re
  re="^(task${tab}[^${tab}]+${tab}[^${tab}]+|state${tab}.+|meta${tab}[a-z]+${tab}.*)\$"
  # bytes, not characters: the same answer in every locale, and for a file with a NUL or a broken UTF-8 byte
  [ -f "${f}" ] && LC_ALL=C grep -aEq "${re}" "${f}" 2>/dev/null && ! LC_ALL=C grep -aEvq "${re}" "${f}" 2>/dev/null \
    && ! LC_ALL=C grep -aq $'\r' "${f}" 2>/dev/null && LC_ALL=C tr -d '\0' < "${f}" 2>/dev/null | cmp -s - "${f}"
}

# run_guard_done <marker>: true when the hook already marked the run DONE (an inactive marker).
run_guard_done() { grep -qx 'kind=DONE' "$1.status" 2>/dev/null; }

# first_open_row <state.md>: prints "<phase> (<status>)" for the first row that is not committed.
first_open_row() {
  awk -F'|' '/^\|[[:space:]]*[0-9]+[a-z]?[[:space:]]*\|/ {
    p=$2; s=$3; gsub(/[[:space:]]/, "", p); gsub(/[[:space:]]/, "", s)
    # the cell reaches the model context: keep it to a short plain token
    if (s != "committed") { gsub(/[^A-Za-z0-9_-]/, "", s); gsub(/[^0-9a-z]/, "", p); print substr(p, 1, 10) " (" substr(s, 1, 30) ")"; exit }
  }' "$1" 2>/dev/null
}

# read_capped <file>: the file's first MiB, only for a regular readable file (run files are session-written)
read_capped() { [ -f "$1" ] && [ -r "$1" ] && head -c 1048576 "$1" 2>/dev/null; }

# pending_merge_urls <file>...: the url of every `Merge pending:` or `Awaiting merge:` PR with no `Merged:` line in
# any of the files, PR-url shaped only
pending_merge_urls() {
  local f
  for f in "$@"; do read_capped "${f}"; echo; done \
    | awk '/^Merge pending:[[:space:]]/ && $3 != "" { add($3) }
           /^[^[:alnum:]]*Awaiting merge:/ { urls($0, 0) }
           /^[^[:alnum:]]*Merged:[[:space:]]/ { urls($0, 1) }
           function add(u) { if (!(u in seen)) { seen[u] = 1; order[++n] = u } }
           # each url of a line, without the markdown around it: [#1](url), `url`, **url**
           function urls(line, done, u) { while (match(line, /https:\/\/[A-Za-z0-9._~:\/?#@!$&=%+-]+/)) {
             u = substr(line, RSTART, RLENGTH); line = substr(line, RSTART + RLENGTH); sub(/[.:!?\/]+$/, "", u)
             if (done) merged[u] = 1; else add(u) } }
           END { for (i = 1; i <= n; i++) if (!(order[i] in merged)) print order[i] }' \
    | grep -E '^https://[^/[:space:]]+/[^[:space:]]+/(pull|merge_requests)/[0-9]+$'
}

# whole_urls: each url of stdin on its own line, without trailing punctuation or slash, to compare as a whole
whole_urls() {
  grep -oE 'https://[A-Za-z0-9._~:/?#@!$&=%+-]+' | sed -E 's@[.:!?/]+$@@'
}

# awaiting_merge_only <task file> <state.md>: true when closeout left the task in _todos/ only for merges the owner
# makes (D7): closeout wrote `Awaiting merge: <url>` in the task file, the run recorded that url (`PR:` or
# `Merge pending:` in state.md) and it is not recorded `Merged:`. An open
# PR alone is never enough: validation, the final review and closeout may still be ahead.
awaiting_merge_only() {
  read_capped "$1" | grep -q '^[^[:alnum:]]*Awaiting merge:' || return 1
  local url recorded awaited
  recorded=$(read_capped "$2" | grep -E '^(PR|Merge pending):' | whole_urls)
  awaited=$(read_capped "$1" | grep '^[^[:alnum:]]*Awaiting merge:' | whole_urls)
  while IFS= read -r url; do
    grep -qxF -- "${url}" <<< "${recorded}" && grep -qxF -- "${url}" <<< "${awaited}" && return 0
  done < <(pending_merge_urls "$1" "$2")
  return 1
}

# run_guard_open <marker>: one "  - <target>: <what is open>" line per open target; nothing when finished.
run_guard_open() {
  local KIND A B ROW STATE TASK_FILE coordinator=0
  grep -Fxq $'meta\tcoordinator\ton' "$1" && coordinator=1
  while IFS=$'\t' read -r KIND A B || [ -n "${KIND}" ]; do  # `|| [ -n ]`: a last line without a newline
    A=${A%$'\r'}; B=${B%$'\r'}  # a CRLF marker
    case "${KIND}" in
      task)
        TASK_FILE=$(compgen -G "${A}/docs/tasks_manager/_todos/${B}-*.md" | head -1)
        if [ -n "${TASK_FILE}" ]; then
          ROW=""
          STATE="${A}/docs/tasks_manager/_runs/${B}/state.md"
          [ -f "${STATE}" ] && ROW=$(first_open_row "${STATE}")
          if [ -z "${ROW}" ] && [ -f "${STATE}" ] && awaiting_merge_only "${TASK_FILE}" "${STATE}"; then
            :  # closed out, only the owner's merges are left: finished
          elif [ -n "${ROW}" ]; then
            echo "  - ${B}: phase ${ROW} in ${STATE}"
          elif [ -f "${STATE}" ]; then
            echo "  - ${B}: every phase is committed; final validation, final review and closeout remain"
          else
            echo "  - ${B}: not started (no run state yet)"
          fi
        fi ;;
      state)
        if [ -f "${A}" ]; then
          ROW=$(first_open_row "${A}")
          if [ -n "${ROW}" ]; then
            echo "  - ${A}: phase ${ROW}"
          elif [ "${coordinator}" = 1 ] && ! python3 -I "$(dirname "${BASH_SOURCE[0]}")/../../lib/plan_receipt.py" "${A}"; then
            echo "  - ${A}: final review and closeout require a current plan receipt; the execution worker records it after validation"
          fi
        else
          echo "  - ${A}: the state file is missing; find it or disarm with: at run-guard disarm"
        fi ;;
    esac
  done < "$1"
}

# unblocked_work <marker>: true when an armed run has work it can do without the owner: a state row that is
# implementing, reviewing or fixing, or pending with no `After:` dependency (the task file's phase line, else the
# previous row) on a row that is parked or blocked, directly or through another waiting row. All rows committed
# (closeout), no run state yet, or an unreadable state file are not unblocked: the question may be asked. Used by
# coordinator-tools.sh to refuse AskUserQuestion while there is something else to do.
unblocked_work() {
  local KIND A B STATE TASK_FILE
  while IFS=$'\t' read -r KIND A B || [ -n "${KIND}" ]; do
    A=${A%$'\r'}; B=${B%$'\r'}
    TASK_FILE=/dev/null
    case "${KIND}" in
      task)
        TASK_FILE=$(compgen -G "${A}/docs/tasks_manager/_todos/${B}-*.md" | head -1)
        [ -n "${TASK_FILE}" ] || continue
        STATE="${A}/docs/tasks_manager/_runs/${B}/state.md" ;;
      state) STATE="${A}" ;;
      *) continue ;;
    esac
    [ -f "${STATE}" ] && [ -r "${STATE}" ] || continue
    awk -F'|' -v tf="${TASK_FILE}" '
      FILENAME == tf {
        if ($0 ~ /^#+[ \t]+Phase[ \t]+[0-9]+/) { cur = $0; sub(/^#+[ \t]+Phase[ \t]+/, "", cur); sub(/[^0-9].*/, "", cur) }
        else if (cur != "" && $0 ~ /^[ \t]*After:/) { a = $0; sub(/^[ \t]*After:[ \t]*/, "", a); after[cur] = a; has[cur] = 1 }
        next }
      /^\|[[:space:]]*[0-9]+[a-z]?[[:space:]]*\|/ { p = $2; s = $3; gsub(/[[:space:]]/, "", p); gsub(/[[:space:]]/, "", s); ord[++n] = p; st[p] = s }
      END {
        for (round = 0; round < n; round++) for (i = 1; i <= n; i++) {
          p = ord[i]; if (st[p] != "pending" || bl[p]) continue
          deps = ""; if (has[p]) deps = after[p]; else if (i > 1) deps = ord[i - 1]
          while (match(deps, /[0-9]+[a-z]?/)) { d = substr(deps, RSTART, RLENGTH); deps = substr(deps, RSTART + RLENGTH)
            if (st[d] == "parked" || st[d] == "blocked" || bl[d]) { bl[p] = 1; break } }
        }
        for (i = 1; i <= n; i++) { p = ord[i]; if (st[p] ~ /^(implementing|reviewing|fixing)$/ || (st[p] == "pending" && !bl[p])) exit 0 }
        exit 1 }' "${TASK_FILE}" "${STATE}" 2>/dev/null && return 0
  done < "$1"
  return 1
}

# run_guard_armed <session>: true when <session> armed the run guard (a marker in the guard dir) and the run is not
# marked DONE. Used by block-dangerous-git.sh to fence the raw merge commands in an armed run.
run_guard_armed() {
  local dir="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}" s
  s=$(printf '%s' "$1" | tr -cd 'A-Za-z0-9._-')
  [ -n "${s}" ] && [ -f "${dir}/${s}" ] && ! run_guard_done "${dir}/${s}"
}
