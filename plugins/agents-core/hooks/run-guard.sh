#!/bin/bash
# Stop hook: a session that armed the run guard (`at run-guard arm`, done by
# agents-core:execute-plan when it opens a run) may only end a turn while guarded work is open
# if its last message says why, on a line of its own:
#
#   Run: WAITING <live task or timer ID> <optional description> (direct Claude coordinator)
#   Run: BLOCKED owner-only: <item> | reply: <words or command>
# An unsupervised Codex coordinator waits for workers inside its current turn. A completion
# notification alone does not establish that the client will start another parent turn.
#
# A merge is never a stop (D7): `Run: BLOCKED merge: …`, or a BLOCKED naming a PR url, is sent back with the
# `at pr stack` hint; a BLOCKED that is no owner item and only names a push or a new PR of the current branch that the
# git rules allow, with the push command. Every armed
# run lets BLOCKED through only for an owner item (lib/grants.py: owner_items, or a whole item of a task's
# `Owner only:` line; a child task without the section inherits its Parent's, up to 3 levels), with a `| reply:` part
# (asked for once); anything else is sent back (counted). `review cap` needs a `Note: review cap reached:` line in a
# guarded state file; at level decide or full a new gate is the run's to rule. A supervised worker (AGENTS_SUPERVISOR set) needs no reply part, and is strict only when `sup_ask.py
# level` reads its task's autonomy level as decide (the items above) or full (tool owner acts and `data-loss:`: the
# tick decides the rest, D5); the send-back says to ask the supervisor with `at sup ask`.
# At level decide or full (a grant record's level, or the supervised level) an owner-only BLOCKED is sent back while a
# guarded state file holds an open `Note: parked ... decide:` park (decide_parks): the run decides those first.
# A direct Claude coordinator's WAITING is accepted when any word on it is a live task or timer id, or when a
# subagent is in flight; the send-back lists the live ids.
# A slow matcher or a slow or failing `sup_ask.py` fails open, a failing matcher does not; an unreadable task file adds
# no items.
# The DONE notice lists every `Merge pending:` PR of the run's state files with no `Merged:` line.
#
# A WAITING stop may carry `Needs you: <question>` just above its Run: line: the owner is notified (kind ASK)
# once per distinct question, including when Codex must continue waiting inside its turn. A question whether to push
# a work branch or open its PR is sent back unsent: the run has that authority (pr_question).
#
# A supervised worker (AGENTS_SUPERVISOR set) may also end on `Run: HANDOFF` as its last line: it passed its
# context budget and handed off in state.md; the supervisor's watcher starts a fresh session for the task.
# An unsupervised session may end on it too once hooks/context-guard.sh wrote <session_id>.ctx (its context past the
# budget): the stop is HANDOFF and the owner is told (notice and systemMessage) to `/clear`, then `/agents-core:execute-plan <ids>`.
#
# As the Notification hook (`run-guard.sh notification`), an armed run's permission prompt notifies the owner (kind
# PROMPT), or, for a supervised worker, queues a watcher notice of kind `prompt`; see the entry point below.
#
# Anything else is sent back to the next open row (exit 2 + reason on stderr). The guard is keyed
# by session id, so other sessions in the same checkout are never touched. When every guarded task
# is archived and every guarded state file is fully committed it marks the run DONE (below) and
# passes every later stop.
#
# Marker: ${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-~/.local/state}/agents-template/run-guard}/<session_id>
#   task<TAB><repo root><TAB><TASK-ID>    open while docs/tasks_manager/_todos/<TASK-ID>-*.md exists
#   state<TAB><path to state.md>          open while a table row is not `committed`
#   meta<TAB>key<TAB>value                pid, cwd, armed: written by `at run-guard arm`
# <session_id>.status: key=value lines written at every stop this hook lets through: last_stop,
#   kind (WAITING | BLOCKED | GAVE_UP | EMPTY | DONE | HANDOFF), text (one line, capped), transcript, mode.
#   kind=DONE makes the marker inactive until a new `at run-guard arm`.
# <session_id>.ctx: the context past the budget, written by context-guard.sh (unsupervised runs only).
# <session_id>.sent/<key>: one empty file per owner notification already sent (write_status also
#   notifies, through `at notify`; see notify_owner).
#
# Never traps a session: no marker, no jq, an empty final message, five sent-backs in a row (then every repeat of that same refusal while
# no state row changes), or
# nothing open but a state file that no longer exists all let the stop through.

umask 077  # the guard dir and its files hold message text: private
GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
MAX_SENT_BACK=5
CODEX_IN_TURN=""
[ "${1:-}" = codex ] && [ -z "${AGENTS_SUPERVISOR:-}" ] && CODEX_IN_TURN=1

IFS= read -r -d '' INPUT || true  # read first, with a builtin: an unread payload breaks the writer's pipe
[ -d "${GUARD_DIR}" ] || { echo '{}'; exit 0; }
command -v jq >/dev/null || { echo "run-guard: jq is missing, the guard is off" >&2; echo '{}'; exit 0; }

SESSION=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' | tr -cd 'A-Za-z0-9._-')
MARKER="${GUARD_DIR}/${SESSION}"
if [ -z "${SESSION}" ] || [ ! -f "${MARKER}" ]; then
  echo '{}'
  exit 0
fi
# sourced only for a session that armed the guard; a missing lib lets the stop through quietly
. "$(dirname "${BASH_SOURCE[0]}")/lib/run-open.sh" 2>/dev/null || { echo '{}'; exit 0; }
if run_guard_done "${MARKER}"; then
  echo '{}'
  exit 0
fi
COUNT_FILE="${MARKER}.count"
CLAUDE_COORDINATOR=""
if [ -z "${1:-}" ] && [ -z "${AGENTS_SUPERVISOR:-}" ] && grep -Fxq $'meta\tcoordinator\ton' "${MARKER}"; then
  CLAUDE_COORDINATOR=1
fi

# write_status <kind> <text>: the one place .status is written (temp file + mv, so a reader never
# sees half a file). text is printable ASCII on one line of at most 300 characters (so no cut splits a
# character and no Unicode line separator survives) and is never evaluated.
ascii() { LC_ALL=C tr '\r\t' '  ' | LC_ALL=C tr -cd '\040-\176'; }  # drops newlines
write_status() {
  local text tmp="${MARKER}.status.$$"
  text=$(printf '%s' "$2" | tr '\n' ' ' | ascii | cut -c1-300)
  { {
    echo "last_stop=$(date +%Y-%m-%dT%H:%M:%S%z)"
    echo "kind=$1"
    echo "text=${text}"
    echo "needs=${ASK:-}"
    echo "transcript=$(printf '%s' "${INPUT}" | jq -r '.transcript_path // ""' | ascii)"
    echo "mode=$(printf '%s' "${INPUT}" | jq -r '.permission_mode // ""' | ascii)"
  } > "${tmp}"; } 2>/dev/null && mv -f "${tmp}" "${MARKER}.status" 2>/dev/null || rm -f "${tmp}"
  sup_signal "$1" "${text}"
  notify_owner "$1" "${text}"
}

# sup_event <args...>: lib/sup_event.py for a supervised session (AGENTS_SUPERVISOR set). Exit 0 only when the
# event was written and the worker's registry row found (and, for `waiting`, the request is open); stdout "watcher"
# says the profile's watcher is alive. Bounded: `timeout` when there is one, else the 4 s lock wait inside python.
# The caller never lets a failure here change the stop.
sup_event() {
  local lib="$(dirname "${BASH_SOURCE[0]}")/../lib/sup_event.py" t=()
  [ -n "${AGENTS_SUPERVISOR:-}" ] || return 1
  command -v timeout >/dev/null && t=(timeout 5)
  "${t[@]}" python3 -I "${lib}" "$@" --session "${SESSION}" 2>/dev/null
}

# sup_signal <kind>: the same stop as an event in the supervisor's log. SUP_HANDLED=1 when it was written and the
# supervisor's watcher is alive: the tick decides, so notify_owner stays quiet.
SUP_HANDLED=""
KEY=""  # the refusal the cap gave up on (.count, the GAVE_UP notice)
ASK=""  # the `Needs you:` question of this stop, written to .status for `at task status --all`
sup_signal() {
  local what=() out
  case "$1" in
    DONE) what=(done close_questions=moot) ;;  # the registry side closes this session's open questions as moot
    BLOCKED) what=(stopped "status=$1" "reason=$2") ;;
    GAVE_UP|EMPTY) what=(stopped "status=$1") ;;
    *) return 0 ;;
  esac
  out=$(sup_event "${what[@]}") && [ "${out}" = watcher ] && SUP_HANDLED=1
  return 0
}

# notify_owner <kind> <text> [key]: tells the owner about a stop that needs them or a run that ended, through
# `at notify` (the owner's own command). Detached with every fd redirected, so the hook never waits,
# prints, or changes its exit code; any failure (no python3, no `at`, no command) is silent.
# The event key is a hash (once per distinct decision; DONE once per arm), never raw text; [key] overrides it.
notify_owner() {
  local at ids title key cwd
  case "$1" in BLOCKED|GAVE_UP|EMPTY|DONE|HANDOFF|ASK|PROMPT) ;; *) return 0 ;; esac
  [ -z "${SUP_HANDLED}" ] || return 0
  at="$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" 2>/dev/null && pwd)/at"
  cwd=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""')  # the harness's cwd, never the marker's (session-writable)
  [ -x "${at}" ] || return 0
  # never relay the message; the refusal's key makes a later give-up on another state a new notice
  [ "$1" = GAVE_UP ] && set -- GAVE_UP "the guard let a stop through (details: at run-guard status)" \
    "$(printf '%s' "GAVE_UP ${KEY}" | cksum | cut -d' ' -f1)"
  ids=$(awk -F'\t' '$1 == "task" { sub(/\r$/, "", $3); printf "%s ", $3 }' "${MARKER}" 2>/dev/null | ascii | cut -c1-100)
  title="Run $1: ${ids}${2}"
  [ "$1" = DONE ] && title="Run finished: ${ids}${MERGE_NOTE}"
  key=${3:-$(printf '%s' "$1 $2" | cksum | cut -d' ' -f1)}
  ( export AGENTS_RUN_GUARD_DIR="$(cd "${GUARD_DIR}" 2>/dev/null && pwd)"  # absolute before the cd
    cd "${cwd}" 2>/dev/null  # where `git config agents.notifyCommand` is read; AGENTS_NOTIFY_CMD needs no cwd
    printf 'tasks: %s\nreason: %s\n' "${ids}" "$2" | "${at}" notify "$(printf '%s' "${title}" | cut -c1-200)" \
      --event "$(printf '%s' "$1" | tr A-Z a-z)-${key}" --session "${SESSION}" >/dev/null 2>&1 & ) >/dev/null 2>&1
  return 0
}

# sup_prompt <text> <key>: a supervised worker's permission prompt as a watcher notice in the profile's queue
# (`at sup queue`: source watcher, non-blocking, notice kind `prompt`, the task from the worker's registry row), once
# while an open notice carries the same key. Only the owner can answer a permission prompt, so it reaches the owner
# too, with the same key: naming the queue entry, or plain when the queue write fails (no profile, no row).
# Detached and bounded like notify_owner; any failure is silent.
sup_prompt() {
  local t=()
  command -v timeout >/dev/null && t=(timeout 10)
  ( qid=$("${t[@]}" python3 -I - "$(dirname "${BASH_SOURCE[0]}")/../lib" "${SESSION}" "$1" "$2" <<'PY' 2>/dev/null
import os, sys
sys.path.insert(0, sys.argv[1])
import sup_state as s
session, text, key = sys.argv[2:5]
profile = s.current_profile()
if not profile or not s.profile_dir(profile, create=False).is_dir():
    sys.exit(1)
with s.locked(profile, wait=4):
    row = s.worker_for(profile, session=session)
    if not row:
        sys.exit(1)
    task = row.get("task") or os.environ.get("AGENTS_SUP_TASK") or ""
    task = task if s.TASK.match(task) else None
    qid = next((q["id"] for q in s.queue(profile) if q.get("notice") == "prompt" and q.get("key") == key), None)
    if not qid:
        qid = s.queue_add(profile, task, f"prompt {task or ''}: {text}"[:200], source="watcher", blocking=False)
        s.queue_mark(profile, qid, notice="prompt", key=key)
    print(qid)
PY
    ) && [ -n "${qid}" ] && notify_owner PROMPT "supervisor ${AGENTS_SUPERVISOR} queued ${qid}: $1" "$2" \
      || notify_owner PROMPT "$1" "$2"
  ) </dev/null >/dev/null 2>&1 &
  return 0
}

# Notification entry point (`run-guard.sh notification`, matcher permission_prompt): an armed run's permission prompt
# reaches the owner as kind PROMPT; a supervised worker's also goes to the supervisor's queue. The once-only key is
# the hash of the session and the message plus a 10-minute bucket (AGENTS_PROMPT_BUCKET in tests): a burst notifies
# once, a later prompt with the same generic text notifies again. Always exits 0 and prints {}: never blocks the session.
if [ "${1:-}" = notification ]; then
  if [ "$(printf '%s' "${INPUT}" | jq -r '.notification_type // ""' 2>/dev/null)" = permission_prompt ]; then
    PROMPT_TEXT=$(printf '%s' "${INPUT}" | jq -j '.message // ""' 2>/dev/null | tr '\n' ' ' | ascii | cut -c1-300)
    PROMPT_TEXT="${PROMPT_TEXT:-a permission prompt is waiting}"
    BUCKET=$(printf '%s' "${AGENTS_PROMPT_BUCKET:-$(( $(date +%s) / 600 ))}" | tr -cd '0-9' | cut -c1-12)
    PROMPT_KEY="$(printf '%s' "${SESSION} ${PROMPT_TEXT}" | cksum | cut -d' ' -f1)-${BUCKET:-0}"
    if [ -n "${AGENTS_SUPERVISOR:-}" ]; then
      sup_prompt "${PROMPT_TEXT}" "${PROMPT_KEY}"
    else
      notify_owner PROMPT "${PROMPT_TEXT}" "${PROMPT_KEY}"
    fi
  fi
  echo '{}'
  exit 0
fi

# marker_targets: "<kind><TAB><a><TAB><b>" per task or state line of the marker, CR stripped
marker_targets() {
  local kind a b
  while IFS=$'\t' read -r kind a b || [ -n "${kind}" ]; do
    case "${kind}" in task|state) printf '%s\t%s\t%s\n' "${kind}" "${a%$'\r'}" "${b%$'\r'}" ;; esac
  done < "${MARKER}"
}

# A checkpoint can have a blocked phase and a different worker still implementing,
# reviewing or fixing. Pending phases alone may all depend on the owner's decision.
has_active_phase() {
  local kind path task
  while IFS=$'\t' read -r kind path task; do
    if [ "${kind}" = task ]; then
      compgen -G "${path}/docs/tasks_manager/_todos/${task}-*.md" >/dev/null || continue
      path="${path}/docs/tasks_manager/_runs/${task}/state.md"
    fi
    if read_capped "${path}" | LC_ALL=C grep -E '^\|[[:blank:]]*[0-9]+[a-z]?[[:blank:]]*\|[[:blank:]]*(implementing|reviewing|fixing)[[:blank:]]*\|' >/dev/null; then
      return 0
    fi
  done < <(marker_targets)
  return 1
}

# pending_merges: the pending PR urls (lib/run-open.sh) across the run's state files
pending_merges() {
  local kind a b files=()
  while IFS=$'\t' read -r kind a b; do
    if [ "${kind}" = task ]; then
      files+=("$(compgen -G "${a}/docs/tasks_manager/_todos/${b}-*.md" | head -1)")
      a="${a}/docs/tasks_manager/_runs/${b}/state.md"
    fi
    files+=("${a}")
  done < <(marker_targets)
  [ "${#files[@]}" -gt 0 ] && pending_merge_urls "${files[@]}"
}
# resume_targets: what /agents-core:execute-plan takes: a task's id; a plan's `task_file:`, else its state.md. A target
# with a character outside [A-Za-z0-9._/-] (free text the owner would paste) is printed as `?`
resume_targets() {
  local kind a b plan LC_ALL=C
  while IFS=$'\t' read -r kind a b; do
    if [ "${kind}" = task ]; then
      case "${b}" in *[!A-Za-z0-9._/-]*) b='?' ;; esac
      printf '%s\n' "${b}"; continue
    fi
    plan=$(read_capped "${a}" | awk 'NR == 1 && !/^---/ { exit } NR > 1 && /^---/ { exit }
      /^task_file:/ { sub(/^task_file:[[:space:]]*/, ""); sub(/[[:space:]]+#.*$/, ""); sub(/[[:space:]]+$/, ""); print; exit }')
    plan=${plan:-${a}}
    case "${plan}" in *[!A-Za-z0-9._/-]*) plan='?' ;; esac
    printf '%s\n' "${plan}"
  done < <(marker_targets)
}
ascii_lines() { LC_ALL=C tr -cd '\012\040-\176'; }

# a marker with no `task` or `state` line (emptied or overwritten) guards nothing and is never marked DONE
grep -Eq $'^(task|state)\t' "${MARKER}" 2>/dev/null || { echo '{}'; exit 0; }
OPEN=$(run_guard_open "${MARKER}")
if [ -z "${OPEN}" ] && [ -n "${CLAUDE_COORDINATOR}" ] && jq -e '
  any(.background_tasks[]?; .type == "subagent" and (.status == "running" or .status == "pending"))
  ' <<< "${INPUT}" >/dev/null; then
  # A closeout worker can commit the final row before delivering its result.
  OPEN="  - Collect the outstanding Claude worker result before closing this run."
fi

if [ -z "${OPEN}" ]; then
  rm -f "${COUNT_FILE}"
  # a merge waiting for the owner never keeps a run open (D7): the run is done and the notice lists them
  MERGES=$(pending_merges)
  N=$(printf '%s' "${MERGES}" | grep -c .)
  MERGE_NOTE="" DONE_TEXT="nothing is open"
  if [ "${N}" -gt 0 ]; then
    WAIT="merges wait"; [ "${N}" = 1 ] && WAIT="merge waits"
    MERGE_NOTE="(${N} ${WAIT} for you)"
    DONE_TEXT="nothing is open; ${N} ${WAIT} for you: $(printf '%s' "${MERGES}" | tr '\n' ' ')"
  fi
  marker_wellformed "${MARKER}" || { echo '{}'; exit 0; }  # a malformed marker (CRLF, stray lines) is never marked DONE
  write_status DONE "${DONE_TEXT}"
  echo '{}'
  exit 0
fi
if ! printf '%s\n' "${OPEN}" | grep -qv 'the state file is missing'; then
  # only vanished state files are left (a run directory removed at closeout): not DONE, but never a trap
  rm -f "${COUNT_FILE}"
  write_status GAVE_UP "the state file is missing"
  echo "run-guard: the state file is missing; letting this stop through." >&2
  echo '{}'
  exit 0
fi

MESSAGE=$(printf '%s' "${INPUT}" | jq -r '.last_assistant_message // ""')
DECLARED=$(printf '%s\n' "${MESSAGE}" | grep -E '^[[:space:]>*_`-]*Run:[*_`]*[[:space:]]*(WAITING|BLOCKED)[*_`]*[[:space:]:-]+[^[:space:]]' | head -1)
# A supervised worker parks on the supervisor's answer with `WAITING supervisor: <id>` as the last non-empty line
# (optional `Run: `, optional surrounding * _ `), when no `Run: BLOCKED|GAVE_UP` is declared and sup_event.py
# accepts the id (an open request of a registered worker). Anything else falls through to the normal guard.
supervisor_park_id() {
  local id
  [ -n "${AGENTS_SUPERVISOR:-}" ] || return 1
  printf '%s\n' "${MESSAGE}" | grep -qE '^[[:space:]>*_`-]*Run:[*_`]*[[:space:]]*(BLOCKED|GAVE_UP)' && return 1
  id=$(printf '%s\n' "${MESSAGE}" | grep -v '^[[:space:]]*$' | tail -1 \
    | sed -nE 's/^[[:space:]*`_]*(Run:[*`_[:space:]]*)?WAITING[*`_[:space:]]*supervisor:[[:space:]]*([A-Za-z0-9-]{1,60})[*`_[:space:]]*$/\2/p')
  printf '%s' "${id}" | grep -qE '^(Q[0-9]+|[a-z0-9][a-z0-9-]*)$' || return 1
  sup_event waiting "resource=${id}" >/dev/null || return 1
  PARK_ID="${id}"
}
# A supervised worker past its context budget ends on `Run: HANDOFF` as the last non-empty line (optional surrounding
# * _ `), with no `Run: BLOCKED|GAVE_UP` declared; the stop is a `stopped status=HANDOFF` event, and only when that
# event was written does it end the turn (the watcher then starts a fresh session). sup_event.py writes it only for a
# registered worker that was sent a context budget note. Anything else falls through.
ends_on_handoff() {
  printf '%s\n' "${MESSAGE}" | grep -qE '^[[:space:]>*_`-]*Run:[*_`]*[[:space:]]*(BLOCKED|GAVE_UP)' && return 1
  printf '%s\n' "${MESSAGE}" | grep -v '^[[:space:]]*$' | tail -1 \
    | grep -qE '^[[:space:]*`_]*Run:[*`_[:space:]]*HANDOFF[*`_[:space:]]*$'
}
supervisor_handoff() {
  [ -n "${AGENTS_SUPERVISOR:-}" ] || return 1
  ends_on_handoff || return 1
  local out
  out=$(sup_event stopped "status=HANDOFF") || return 1
  [ "${out}" = watcher ] && SUP_HANDLED=1  # no live watcher: notify_owner tells the owner, nobody else would start it
  return 0
}
# at_bounded <dir> <args...>: `at` run in <dir>, through a 5 s `timeout` when there is one; stderr dropped
AT_BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" 2>/dev/null && pwd)/at"
at_bounded() {
  local dir="$1" t=(); shift
  command -v timeout >/dev/null && t=(timeout 5)
  ( cd "${dir}" 2>/dev/null && "${t[@]}" "${AT_BIN}" "$@" 2>/dev/null )
}
# unattended_owner_only <file> [depth]: "section" when the file has an `### Unattended run` section, then that
# section's `Owner only:` line, if any. A file with no section inherits its parent's (its first `| Parent | <ID> |` row,
# looked up next to it, in _todos/ and in _todos_archived/; up to 3 levels), as sup.unattended does for the tick.
# Nothing for an unreadable file (fails open).
unattended_owner_only() {
  local out parent d f depth="${2:-0}"
  out=$(read_capped "$1" | awk '/^#+[[:space:]]/ { ins = ($0 ~ /^###[[:space:]]+Unattended run[[:space:]]*$/); if (ins) print "section"; next }
       ins && tolower($0) ~ /^[^a-z0-9]*owner only[^a-z0-9]*:/ { print; exit }' | ascii_lines)
  if [ -z "${out}" ] && [ "${depth}" -lt 3 ]; then
    parent=$(read_capped "$1" | sed -nE 's/^\|[[:space:]]*Parent[[:space:]]*\|[[:space:]]*([^[:space:]|]+)[[:space:]]*\|.*/\1/p' | head -1)
    if printf '%s' "${parent}" | grep -qE '^[A-Za-z0-9][A-Za-z0-9._-]*$'; then  # sup.ID_RE
      for d in "$(dirname "$1")" "$(dirname "$1")/../_todos" "$(dirname "$1")/../_todos_archived"; do
        f=$(compgen -G "${d}/${parent}-*.md" | head -1)
        [ -n "${f}" ] && { unattended_owner_only "${f}" $((depth + 1)); return; }
      done
    fi
  fi
  [ -z "${out}" ] || printf '%s\n' "${out}"
}
# strict_scan: every armed run is strict (STRICT=1). OWNER_ONLY holds the `Owner only:` lines of its targets; a
# state target's plan is its frontmatter `task_file:`, relative to its checkout. OWNER_REVIEWS=1 when a target's level
# is strict (review cap and new gate are then the owner's); an owner-started run with no record reads decide. Once.
STRICT="" OWNER_ONLY="" SCANNED="" RUN_LEVEL="" OWNER_REVIEWS=""
strict_scan() {
  local kind a b file root out shown
  [ -z "${SCANNED}" ] || return 0
  SCANNED=1
  STRICT=1
  while IFS=$'\t' read -r kind a b; do
    file=""
    if [ "${kind}" = task ]; then
      file=$(compgen -G "${a}/docs/tasks_manager/_todos/${b}-*.md" | head -1)
      shown=""
      printf '%s' "${b}" | grep -qE '^[A-Z][A-Z0-9]*-[0-9]+$' && shown=$(at_bounded "${a}" grant show "${b}" | head -c 4096)
      printf '%s\n' "${shown}" | grep -qE '; level strict( |$)|; level unset( \(|$)' && OWNER_REVIEWS=1
      # the run's level for decide_parks: decide or full on any guarded task
      printf '%s\n' "${shown}" | grep -qE '; level (decide|full)( |$)|; level unset, runs as (decide|full)( |$)' && RUN_LEVEL=decide
    else
      file=$(read_capped "${a}" | awk 'NR == 1 && !/^---/ { exit } NR > 1 && /^---/ { exit }
                  /^task_file:/ { sub(/^task_file:[[:space:]]*/, ""); sub(/[[:space:]]+#.*$/, ""); sub(/[[:space:]]+$/, ""); print; exit }')
      if [ -n "${file}" ] && [ "${file#/}" = "${file}" ]; then
        root=$(git -C "$(dirname "${a}")" rev-parse --show-toplevel 2>/dev/null) && file="${root}/${file}" || file=""
      fi
    fi
    out=""
    [ -n "${file}" ] && out=$(unattended_owner_only "${file}")
    OWNER_ONLY+=$(printf '%s\n' "${out}" | sed 1d)$'\n'
  done < <(marker_targets)
}
# sup_scan: for a supervised worker, `sup_ask.py level` (the tick's own reading: grants.level, and the task's
# `Owner only:` line following Parent), bounded. At decide or full the stop is strict (STRICT=1, SUP_LEVEL): decide
# holds it to that line or a `data-loss:` item, full to a `data-loss:` item only (the tick decides the rest, D5).
# strict, an unknown level, or a slow or failing lookup: nothing, today's behaviour. Once.
DATA_LOSS_ONLY="Owner only: anything that loses data or evidence"
SUP_LEVEL=""
sup_scan() {
  local t=() out line
  [ -z "${SCANNED}" ] || return 0
  SCANNED=1
  command -v timeout >/dev/null && t=(timeout 5)
  out=$(CLAUDE_CODE_SESSION_ID="${SESSION}" "${t[@]}" python3 -I "$(dirname "${BASH_SOURCE[0]}")/../lib/sup_ask.py" level \
    2>/dev/null | head -c 4096 | ascii_lines)
  [ "$(printf '%s\n' "${out}" | head -1)" = "level strict" ] && OWNER_REVIEWS=1
  case "$(printf '%s\n' "${out}" | head -1)" in
    "level decide") OWNER_ONLY="$(printf '%s\n' "${out}" | sed -n 2p)"$'\n' ;;  # sup_ask fills in the default line
    "level full") OWNER_ONLY="" ;;
    *) return 0 ;;
  esac
  SUP_LEVEL="${out#level }"; SUP_LEVEL="${SUP_LEVEL%%$'\n'*}"
  STRICT=1 OWNER_ONLY+="${DATA_LOSS_ONLY}"$'\n' RUN_LEVEL=decide
}
# scan_run: the strict check that fits the session (sup_scan under AGENTS_SUPERVISOR, else strict_scan)
scan_run() { if [ -n "${AGENTS_SUPERVISOR:-}" ]; then sup_scan; else strict_scan; fi; }
# cap_reached: true when a guarded state file says no further review gate is given (`Note: review cap reached:`)
cap_reached() {
  local kind a b
  while IFS=$'\t' read -r kind a b; do
    [ "${kind}" = task ] && a="${a}/docs/tasks_manager/_runs/${b}/state.md"
    read_capped "${a}" | grep -q '^Note: review cap reached:' && return 0
  done < <(marker_targets)
  return 1
}

# owner_items_check <item>: lib/grants.py is the one owner-item list. Sets ITEMS (the default items of this run,
# for the send-back) and returns 0 when <item> (at most 300 characters) is one of them or of a task's `Owner only:`
# line, or when the matcher is too slow or there is no python3 (124, 127: fail open); 1 otherwise.
ITEMS=""
owner_items_check() {
  local t=() rc classes=1 item="$1"
  [ "${#item}" -le 300 ] || item=""  # also keeps the argument under the exec limit
  [ "${SUP_LEVEL}" = full ] || [ "${SUP_LEVEL}" = decide ] && classes=""
  command -v timeout >/dev/null && t=(timeout 5)
  ITEMS=$(printf '%s' "${OWNER_ONLY}" | "${t[@]}" python3 -I -c 'import sys
sys.path.insert(0, sys.argv[1])
import grants
item, rules, classes, reached = sys.argv[2], bool(sys.argv[3]), bool(sys.argv[4]), bool(sys.argv[5])
acts = grants.owner_acts(rules, reached)
# a supervised worker has no default classes: the supervisor decides what is not on the task line or a tool owner act
classes = grants.OWNER_CLASSES if classes else ()
print(", ".join([*classes, *acts]))
ok = item and grants.armed_owner_match(item, sys.stdin.read().split("\n"), acts, classes)
sys.exit(0 if ok else 3)' "$(dirname "${BASH_SOURCE[0]}")/../lib" "${item}" "${OWNER_REVIEWS}" "${classes}" "$(cap_reached && echo 1)" 2>/dev/null); rc=$?
  [ -n "${item}" ] || return 1
  case "${rc}" in 0|124|127) return 0 ;; esac
  return 1
}

# push_command <what is blocked>: when that text is only about pushing the current branch of the session's cwd or
# opening its PR, and the owner's git rules (lib/git_rules.py) allow the push, the push command; else nothing. The text
# is held to a short word list, so another branch, a repository, a version, a tag, a secret or `not` gets no offer.
# simplicity: the session's cwd only, not a task's other code checkouts
push_command() {
  local cwd t=()
  cwd=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""')
  [ -n "${cwd}" ] && [ -d "${cwd}" ] && [ "${#1}" -le 300 ] || return 0
  command -v timeout >/dev/null && t=(timeout 5)
  "${t[@]}" python3 -I -c 'import re, shlex, subprocess, sys
sys.path.insert(0, sys.argv[1])
import git_rules, grants
def git(*a):
    p = subprocess.run(["git", "-C", sys.argv[2], *a], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""
branch = git("symbolic-ref", "--quiet", "--short", "HEAD")
remote = (git("config", f"branch.{branch}.pushRemote") or git("config", "remote.pushDefault")
          or git("config", f"branch.{branch}.remote") or "origin")
url = git("remote", "get-url", "--push", remote)
if not (branch and url):
    sys.exit()
what = sys.argv[3].lower()
for name in (f"{remote}/{branch}", branch, remote):
    what = re.sub(rf"(?<![\w/.-]){re.escape(name.lower())}(?![\w/-]|\.\w)", " ", what)
if not re.search(r"\bpush(es|ed|ing)?\b|\b(open|creat|rais)(e|ing)?( (a|the))? (prs?|pull requests?)\b", what):
    sys.exit()
words = set("""owner owner-only external i we you need needs to be the a an this that my our your of for and or then
    before is are please can cannot could must should may approval approve permission confirm ok push pushed pushes
    pushing open opening create creating raise raising pr prs pull request requests branch feature current commits
    commit changes change work""".split())
if set(re.findall(r"[^\s,:;.!?()`*_]+", what)) - words:
    sys.exit()
ident = grants.repo_identity(url)
verdict = git_rules.check(ident, "push", branch) if ident else git_rules.strict("push", branch)
if verdict[0] == "allow":
    print(f"git push -u {shlex.quote(remote)} {shlex.quote(branch)}")' \
    "$(dirname "${BASH_SOURCE[0]}")/../lib" "${cwd}" "$1" 2>/dev/null | ascii_lines | head -1
}

# decide_parks: one "  - <state.md> phase <N>: <question>" line (at most 10) per open decide-class park of the run: a
# `Note: parked: decide: <question>` line while some row is parked or blocked, or `Note: parked phase N: decide: ...`
# while row N is (run-state.md, "Parked rows"). An owner-only or unclassified park is not listed.
decide_parks() {
  local kind a b
  while IFS=$'\t' read -r kind a b; do
    if [ "${kind}" = task ]; then
      compgen -G "${a}/docs/tasks_manager/_todos/${b}-*.md" >/dev/null || continue
      a="${a}/docs/tasks_manager/_runs/${b}/state.md"
    fi
    read_capped "${a}" | F="${a}" awk -F'|' '
      /^\|[[:space:]]*[0-9]+[a-z]?[[:space:]]*\|/ { p = $2; s = $3; gsub(/[[:space:]]/, "", p); gsub(/[[:space:]]/, "", s)
        st[p] = s; if (s == "parked" || s == "blocked") any = 1; next }
      /^Note: parked( phase [0-9]+[a-z]?)?: decide:/ {
        ph = ""; if (match($0, /^Note: parked phase [0-9]+[a-z]?/)) { ph = substr($0, 20, RLENGTH - 19) }
        q = $0; sub(/^Note: parked( phase [0-9]+[a-z]?)?: decide:[[:space:]]*/, "", q); n++; P[n] = ph; Q[n] = q }
      END { for (i = 1; i <= n; i++) if (P[i] == "" ? any : (st[P[i]] == "parked" || st[P[i]] == "blocked"))
              print "  - " ENVIRON["F"] (P[i] == "" ? "" : " phase " P[i]) ": " substr(Q[i], 1, 200) }'
  done < <(marker_targets) | ascii_lines | head -10
}

# pr_question <question>: true when it asks the owner to push a work branch or open a PR, to allow it, or to say "push".
# Only the asking position counts, so a list of other questions that mentions a push is left alone. A push to a protected
# branch, a tag, a release, a force push, a fork or a public repository stays a question, and so does every push of a
# run whose state file records an autonomy below L3 (the owner lowered it).
pr_question() {
  local q kind a b act='(push|open|create|raise)'
  q=$(printf '%s' "$1" | tr 'A-Z' 'a-z' | tr -d '`*"')
  printf '%s' "${q}" | grep -qE "^${act} |(^|[^a-z])((should|shall|may|can) (i|we)|ok to|want me to) ${act} |(^|[^a-z])(say|reply|tell me|tell me to) push([^a-z]|\$)" || return 1
  printf '%s' "${q}" | grep -qE '(^|[^a-z])(prs?|pull requests?|branch(es)?)([^a-z]|$)' || return 1
  printf '%s' "${q}" | grep -qE '(^|[^a-z])(tags?|release|force|fork|upstream|public|secrets?|credentials?)([^a-z]|$)|push( [a-z]+)?( to)? (origin/)?(main|master|develop)([^a-z]|$)|^open (the )?(pr|pull request) (#|http)' && return 1
  while IFS=$'\t' read -r kind a b; do
    [ "${kind}" = task ] && a="${a}/docs/tasks_manager/_runs/${b}/state.md"
    read_capped "${a}" | grep -qE '^autonomy:[[:space:]]*L[0-2]' && return 1
  done < <(marker_targets)
  return 0
}

# Typed BLOCKED reasons: SEND_BACK=merge (any run, D7), push (no owner item; the git rules allow the push it names), strict (not an
# owner item) or reply (no `| reply:` part; asked once). The order is sup_ask.escalation_refused's: the default line's
# `code-repo merge` item is always a merge; then an owner item (lib/grants.py, or a whole item of the task's
# `Owner only:` line) is accepted; only then is a leading merge word or a PR url a merge. So
# `Owner only: merge to the release branch` holds that stop.
SEND_BACK=""
if [ -n "${DECLARED}" ]; then
  # the kind is the keyword right after `Run:`, not any word of the line
  DECL_TEXT=$(printf '%s' "${DECLARED}" | sed -E 's/^[^R]*Run:[*_`]*[[:space:]]*(WAITING|BLOCKED)[*_`]*[[:space:]:-]+//')
  DECL_KIND=$(printf '%s' "${DECLARED}" | sed -E 's/^[^R]*Run:[*_`]*[[:space:]]*(WAITING|BLOCKED).*/\1/')
  if [ "${DECL_KIND}" = WAITING ] && [ -n "${CODEX_IN_TURN}" ]; then
    SEND_BACK=wait
  elif [ "${DECL_KIND}" = WAITING ] && [ -n "${CLAUDE_COORDINATOR}" ]; then
    # Claude's Stop payload lists live tasks and scheduled wakeups when the
    # registry is available. The line is accepted when any word on it is a
    # live id, or when a subagent is in flight (it wakes this session
    # whatever the line names). An unrelated cron does not.
    if ! jq -e --arg text "${DECL_TEXT}" '
      ([$text | splits("[[:space:]*_`,;:()]+")] | map(select(length > 0))) as $words |
      ([.background_tasks[]? | select(.status == "running" or .status == "pending") | .id | strings]
        + [.session_crons[]? | .id | strings]) as $live |
      any($words[]; . as $w | $live | any(.[]; . == $w)) or
      any(.background_tasks[]?; .type == "subagent" and (.status == "running" or .status == "pending"))
      ' <<< "${INPUT}" >/dev/null; then
      SEND_BACK=no_wake
    fi
  elif [ "${DECL_KIND}" = BLOCKED ]; then
    LEAD='^[*_`]*(owner(-only)?[*_`]*:[[:space:]]*)?'
    MERGE_WORD="${LEAD}(code-repo[[:space:]]+)?merge"
    # what is blocked, without the `| reply:` part
    WHAT=${DECL_TEXT%%|*}
    ITEM=$(printf '%s' "${WHAT}" | sed -nE 's/^[*_`]*owner-only[*_`]*:[[:space:]]*//p' | sed -E 's/[*_` ]+$//')
    PUSH=""
    if printf '%s' "${DECL_TEXT}" | grep -qiE "${LEAD}code-repo[[:space:]]+merge([^a-z]|\$)"; then
      SEND_BACK=merge
    else
      scan_run
      # a supervised worker below level decide, or with an unknown level, is not strict: any reason stops it
      if [ -n "${STRICT}" ] && owner_items_check "${ITEM}"; then
        # the reply the owner can give, asked for once; a supervised worker's stop goes to the supervisor instead
        if [ -z "${AGENTS_SUPERVISOR:-}" ] && [ "$(cut -d' ' -f2 "${COUNT_FILE}" 2>/dev/null)" != reply ] \
          && ! printf '%s' "${DECL_TEXT}" | grep -qiE '\|[[:space:]]*reply:[[:space:]]*[^[:space:]]'; then
          SEND_BACK=reply
        # at decide or full the run decides its decide-class parks before an owner-only item may stop it
        elif [ -n "${RUN_LEVEL}" ]; then
          PARKS=$(decide_parks)
          [ -z "${PARKS}" ] || SEND_BACK=decide_park
        fi
      elif printf '%s' "${DECL_TEXT}" | grep -qiE "${MERGE_WORD}([^a-z]|\$)" \
        && ! printf '%s' "${DECL_TEXT}" | grep -qiE "${MERGE_WORD}[[:space:]-]+conflict"; then
        SEND_BACK=merge
      elif printf '%s' "${DECL_TEXT}" | grep -qiE 'https?://[^[:space:]]+/(pull|merge_requests)/[0-9]'; then
        SEND_BACK=merge
      else  # no owner item and no merge: a push the rules allow is named, else a strict run sends it back
        printf '%s' "${WHAT}" | grep -qiE 'push|pull request|(^|[^a-z])prs?([^a-z]|$)' && PUSH=$(push_command "${WHAT}")
        if [ -n "${PUSH}" ]; then SEND_BACK=push; elif [ -n "${STRICT}" ]; then SEND_BACK=strict; fi
      fi
    fi
    if [ -n "${CODEX_IN_TURN}${CLAUDE_COORDINATOR}" ] && [ -z "${SEND_BACK}" ] && has_active_phase; then
      SEND_BACK=active
    fi
  fi
fi

if [ -z "${MESSAGE}" ] && { [ -z "${CLAUDE_COORDINATOR}" ] || jq -e '
  any(.background_tasks[]?; .status == "running" or .status == "pending") or
  any(.session_crons[]?; (.id | type) == "string" and (.id | length) > 0)
  ' <<< "${INPUT}" >/dev/null; }; then
  rm -f "${COUNT_FILE}"
  write_status EMPTY "the last message was empty"
  echo '{}'
  exit 0
elif supervisor_handoff; then
  rm -f "${COUNT_FILE}"
  write_status HANDOFF "context budget passed; the supervisor starts a fresh session"
  echo '{}'
  exit 0
elif [ -z "${AGENTS_SUPERVISOR:-}" ] && [ -f "${MARKER}.ctx" ] && ends_on_handoff; then
  # context-guard.sh found the context past the budget: the session handed off in state.md; a fresh one resumes
  rm -f "${COUNT_FILE}"
  CTX=$(tr -cd '0-9' < "${MARKER}.ctx" 2>/dev/null | cut -c1-9)
  TARGETS=$(resume_targets)
  IDS=$(printf '%s\n' "${TARGETS}" | grep -vx '?' | tr '\n' ' ' | ascii | sed 's/ *$//' | cut -c1-200)
  RESUME="context full at ${CTX:-?}: run \`/clear\`, then \`/agents-core:execute-plan${IDS:+ ${IDS}}\`"
  printf '%s\n' "${TARGETS}" | grep -qx '?' && RESUME+=" (a plan path with unsafe characters is left out: add it yourself)"
  write_status HANDOFF "${RESUME}"
  jq -cn --arg m "Run handoff, ${RESUME}" '{systemMessage: $m}'
  exit 0
elif supervisor_park_id; then
  rm -f "${COUNT_FILE}"
  write_status WAITING "supervisor: ${PARK_ID}"
  echo '{}'
  exit 0
elif [ -n "${DECLARED}" ]; then
  # the question on the last non-empty line above the Run: line; a supervised worker asks through `at sup ask`
  if [ "${DECL_KIND}" = WAITING ] && [ -z "${AGENTS_SUPERVISOR:-}" ]; then
    ASK=$(printf '%s\n' "${MESSAGE}" | D="${DECLARED}" awk '$0 == ENVIRON["D"] { print q; exit } NF { q = $0 }' \
      | sed -nE 's/^[[:space:]>*_`-]*Needs you:[*_`]*[[:space:]]*[*_`]*//p' | ascii | sed -E 's/[*_` ]+$//' | cut -c1-300)
    if [ -n "${ASK}" ] && pr_question "${ASK}"; then
      ASK=""
      [ -n "${SEND_BACK}" ] || SEND_BACK=pr_ask
    fi
    [ -n "${ASK}" ] && notify_owner ASK "${ASK}"
  fi
  if [ -z "${SEND_BACK}" ]; then
    rm -f "${COUNT_FILE}"
    # a park the supervisor refused is an ordinary WAITING: the watchdog must not take it for a parked session
    [ -n "${AGENTS_SUPERVISOR:-}" ] && case "${DECL_TEXT}" in supervisor:*) DECL_TEXT="not parked: ${DECL_TEXT}" ;; esac
    write_status "${DECL_KIND}" "${DECL_TEXT}"
    echo '{}'
    exit 0
  fi
fi

# .count: "<refusals in a row>", then "reply" after a request for the reply, or the refusal's key once the cap let it
# through. The cap ends a streak; the key (the refusal reason, the open list and every guarded state row) keeps the SAME
# refusal let through, so a session woken again and again does not collect five more each time. Any row change, or an
# accepted stop (the file is removed), starts a new count.
state_rows() {
  local kind a b
  while IFS=$'\t' read -r kind a b; do
    [ "${kind}" = task ] && a="${a}/docs/tasks_manager/_runs/${b}/state.md"
    read_capped "${a}" | grep -E '^\|[[:blank:]]*[0-9]+[a-z]?[[:blank:]]*\|'
  done < <(marker_targets)
}
KEY=$({ printf '%s\n%s\n' "${SEND_BACK}" "${OPEN}"; state_rows; } | cksum | cut -d' ' -f1)
read -r COUNT GAVE_KEY 2>/dev/null < "${COUNT_FILE}" || true
COUNT=$(printf '%s' "${COUNT:-}" | tr -cd '0-9' | cut -c1-3)  # digits only: the file is never evaluated
COUNT=$(( 10#${COUNT:-0} + 1 ))
# past the cap only the given-up refusal itself stays let through; anything else (no key too) counts again
if [ "${COUNT}" -gt "$(( MAX_SENT_BACK + 1 ))" ] && [ "${GAVE_KEY:-}" != "${KEY}" ]; then
  COUNT=1
fi
if [ "${COUNT}" -gt "${MAX_SENT_BACK}" ]; then
  echo "$(( MAX_SENT_BACK + 1 )) ${KEY}" > "${COUNT_FILE}" 2>/dev/null || rm -f "${COUNT_FILE}"
  write_status GAVE_UP "$(printf '%s' "${MESSAGE}" | tr '\n' ' ')"
  echo "run-guard: sent back ${MAX_SENT_BACK} times in a row; letting this stop through." >&2
  echo '{}'
  exit 0
fi
MARK=""
[ "${SEND_BACK}" = reply ] && MARK=" reply"
if ! echo "${COUNT}${MARK}" > "${COUNT_FILE}" 2>/dev/null; then  # no count, no cap: never trap the session
  write_status GAVE_UP "the sent-back count cannot be written"
  echo "run-guard: cannot write ${COUNT_FILE}; letting this stop through." >&2
  echo '{}'
  exit 0
fi
scan_run  # a strict run is shown the owner-only form (scanned once)

{
  echo "Run guard: this session is executing a run that is not finished, so the turn cannot end here."
  echo "Open:"
  printf '%s\n' "${OPEN}"
  case "${SEND_BACK}" in
    no_wake)
      echo "Claude did not report any id on this WAITING line as an in-flight task or scheduled wakeup, and no subagent is running."
      echo "Collect completed workers and dispatch the next authorized phase. Wait in-turn when the registry is unavailable." ;;
    decide_park)
      echo "This run is at level decide or full, and these parks are yours to decide (\`Note: parked ... decide:\`):"
      printf '%s\n' "${PARKS}"
      echo "Decide each inside \`Authorised\`/\`Defaults\`, add a \`Decision:\` line, set its row back to pending and continue."
      echo "Stop on the owner-only item only when nothing else can proceed." ;;
    active)
      echo "A guarded phase is still recorded as implementing, reviewing or fixing. Reconcile its worker."
      echo "Continue active work. If the owner decision blocks it too, have the execution worker checkpoint that phase as blocked." ;;
    merge)
      echo "A merge waiting for the owner does not stop the run, and the run does not merge a code PR on its own."
      echo "Record it with \`at pr merge <url> --task <ID>\`: it merges only a hub PR or a code PR the owner granted"
      echo "(\`allow merge <ID>\`), and otherwise notes \`Merge pending:\` and notifies the owner. Never merge with gh or git."
      echo "Stack the next work on the PR branch with \`at pr stack <url>\` and continue." ;;
    push)
      echo "The git rules allow this push, so it is not the owner's to do. Run:"
      echo "  ${PUSH}"
      echo "then open the pull request if the run needs one, and continue." ;;
    pr_ask)
      echo "Pushing the work branch and opening its pull request are this run's to do, in every repository of the task: do not"
      echo "ask. Have a worker do both once the required checks pass, and drop the \`Needs you:\` line. The push hook decides"
      echo "each push; only when it answers PARKED write \`Needs you: push to <branch>\`. A required review still comes first."
      echo "A merge that waits for the owner is named on its own, after the PR is open." ;;
    reply)
      echo "Say what the owner should answer: end on \`Run: BLOCKED owner-only: <item> | reply: <words or command>\`." ;;
    strict)
      if [ -n "${SUP_LEVEL}" ]; then
        echo "This worker's task is at supervisor level ${SUP_LEVEL}: the supervisor decides this, not the owner."
      else
        echo "Only an owner item stops an armed run. Decide this inside \`Authorised\`/\`Defaults\`,"
        echo "add a \`Decision:\` line, continue."
      fi
      echo "Owner items: ${ITEMS:-unknown}, and each item of the task's \`Owner only:\` line."
      if printf '%s' "${ITEM:-}" | grep -qiE '^review cap' && ! cap_reached; then
        echo "A review cap is not the owner's yet: no refused review is recorded (no \`Note: review cap reached:\` line)."
        echo "Run \`at peer run\` again: it opens the automatic gate or writes that line. Or log a \`Ruling:\` line, and continue."
      fi
      [ -n "${OWNER_REVIEWS}" ] || echo "A new gate is yours: decide it, log a \`Ruling:\` line and continue." ;;
  esac
  if [ -n "${SUP_LEVEL}" ] && [ -n "${SEND_BACK}" ]; then
    echo "For what you cannot decide, ask the supervisor with \`at sup ask\`, it decides at level ${SUP_LEVEL};"
    echo "end the turn on the \`WAITING supervisor:\` line it prints."
    [ "${SUP_LEVEL}" = full ] && echo "At level full the supervisor decides the \`Owner only:\` items too: only a data-loss item or a tool owner act stops the run."
  fi
  echo "Continue at the first open row, following agents-core:execute-plan (load the skill again if"
  echo "its text is no longer in your context, and resume from state.md, not from memory)."
  echo "A summary of the phase you just finished is not a reason to stop."
  if [ -n "${CODEX_IN_TURN}" ]; then
    echo "Give status updates while the turn stays open. Collect finished workers and advance all runnable tasks."
    echo "If only workers are outstanding, wait for their results in this turn."
  else
    echo "End the turn only with one of these as a line of its own in your last message:"
    if [ -n "${CLAUDE_COORDINATOR}" ]; then
      LIVE=$(jq -r '[(.background_tasks[]? | select(.status == "running" or .status == "pending") | .id | strings),
        (.session_crons[]? | .id | strings)] | join(" ")' <<< "${INPUT}" 2>/dev/null | ascii | cut -c1-300)
      echo "  Run: WAITING <live task or timer ID> <optional description>   (name one of the live IDs: ${LIVE:-none reported})"
    else
      echo "  Run: WAITING <the background job or subagent that will report back>   (it must be running now)"
    fi
  fi
  # the tool owner acts, from lib/grants.py
  [ -n "${ITEMS}" ] || owner_items_check ""
  if [ "${SUP_LEVEL}" = full ]; then
    echo "  Run: BLOCKED owner-only: data-loss: <path or command>   (only when no open row can proceed without it)"
    echo "  Run: BLOCKED owner-only: <tool owner act>: <details>   (a tool refused it to every agent; owner items: ${ITEMS:-unknown})"
  elif [ -n "${SUP_LEVEL}" ]; then
    echo "  Run: BLOCKED owner-only: <one whole item of the task's Owner only: line>   (only when no open row can proceed without it)"
    echo "  Run: BLOCKED owner-only: <tool owner act>: <details>   (a tool refused it to every agent; owner items: ${ITEMS:-unknown})"
  else
    echo "  Run: BLOCKED owner-only: <item> | reply: <words or command>   (only when no open row can proceed without it)"
    echo "  <item> is <class>: <what>, or a whole item of the task's Owner only: line. Classes: ${ITEMS:-unknown}"
  fi
  echo "The owner can switch the guard off with: at run-guard disarm"
} >&2
exit 2
