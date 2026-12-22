#!/bin/bash
# PreToolUse (Bash, Write|Edit) + PostToolUse (Bash) hook, argument `pre` or `post`: the context budget of a run nobody supervises.
# The supervisor enforces a budget on its workers (lib/sup_watch.py); a run guarded only by `at run-guard arm` gets it
# here, keyed by session id like hooks/run-guard.sh:
#
#   post  after a command that ran `git commit`, an armed, unsupervised session past `git config agents.contextBudget`
#         (`at run-guard context` decides; default 150000 without a positive integer autoCompactWindow, 0 = off) gets
#         <guard dir>/<session>.ctx (the context) and the note below as additionalContext. Later commits recheck the budget.
#   pre   opening a phase measures context, with or without .ctx: under budget clears .ctx; over budget writes it and, at
#         `at task phase start`, `at task brief`, a Write, Edit or apply_patch of `_runs/*/phase-*/brief.md`, or an
#         implementer dispatch (Agent) while no state.md row is implementing, reviewing or fixing, adds an advice note
#         (exit 0). With `git config agents.contextGuard strict` (or AT_CONTEXT_GUARD=strict) it refuses instead (exit 2).
#
# The session then ends on `Run: HANDOFF`, which hooks/run-guard.sh lets through only when .ctx exists.
# Reads a Claude transcript or a Codex rollout. Fails open: a supervised session, a command that matches
# none of these, no marker, no jq, no transcript, an unknown format or any `at` failure exits 0; a strict pre with .ctx
# fails closed when the recheck is unavailable. The first test is
# a string match on the payload, so an ordinary Bash call costs no jq and no python.

IFS= read -r -d '' INPUT || true  # read first, with a builtin: an unread payload breaks the writer's pipe
MODE="${1:-}"
[ "${2:-}" = codex ] && export AGENTS_CODEX=1  # hooks.codex.json adds the word; at keeps Codex on the pre-coordinator budget rule
[ -z "${AGENTS_SUPERVISOR:-}" ] || exit 0
case "${MODE}:${INPUT}" in
  post:*git*commit*|pre:*task*brief*|pre:*brief.md*|pre:*phase*start*|pre:*subagent_type*) ;;
  *) exit 0 ;;
esac
GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
[ -d "${GUARD_DIR}" ] || exit 0
command -v jq >/dev/null 2>&1 || exit 0
SESSION=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' 2>/dev/null | tr -cd 'A-Za-z0-9._-')
MARKER="${GUARD_DIR}/${SESSION}"
[ -n "${SESSION}" ] && [ -f "${MARKER}" ] || exit 0
grep -qx 'kind=DONE' "${MARKER}.status" 2>/dev/null && exit 0  # a finished run: the marker is inactive
CMD=$(printf '%s' "${INPUT}" | jq -r '.tool_input.command // ""' 2>/dev/null)
WORD='(^|[^[:alnum:]_.-])'  # the command word starts here: `git`, `/path/to/at`, after `;`, `&&` or `(`

# FORMS: stdin is a Bash command. Exit 0 and print what is left to scan when the whole command is one of three forms
# whose quoted text cannot execute: `cat > <path> <<'TAG'`, `git commit` with a literal message, or one `at` call with
# single-quoted notes. Exit 1: any other command, which the caller scans raw.
IFS= read -r -d '' FORMS <<'PY' || true
import re, sys
s = sys.stdin.read()
PATH = r"[A-Za-z0-9._/~-]+"
WORD = r"[A-Za-z0-9._/:=,@%+-]+"
GAP = r"[ \t]+"


def heredoc(tag):
    """`<<'TAG'`, its body and the closing line; the quoted tag makes the body literal."""
    return rf"<<'(?P<{tag}>[A-Za-z_]\w*)'\n(?:(?!(?P={tag})(?:\n|\Z))[^\n]*\n)*(?P={tag})"


def message(tag):
    return rf"""(?:'[^']*'|"\$\(cat {heredoc(tag)}\n\)")"""


option = rf"(?:-[aqsnv]*m ?{message('m')}|--message[= ]{message('l')}|-F ?(?:'[^']*'|{PATH})|-[aqsnv]+|--[a-z][a-z-]*)"
note = r"(?:--line|--note|--summary|--why)[ =]'[^']*'"
if re.fullmatch(rf"cat > {PATH} {heredoc('c')}\n?", s, re.ASCII) or re.fullmatch(
        rf"git(?:{GAP}-C{GAP}{PATH})?{GAP}commit(?:{GAP}{option})*(?:{GAP}-F - {heredoc('f')})?\n?", s, re.ASCII):
    sys.exit(0)
if re.fullmatch(rf"(?:{PATH}/)?at(?:{GAP}(?:{note}|{WORD}))+\n?", s, re.ASCII):
    sys.stdout.write(re.sub(note, " ", s))
    sys.exit(0)
sys.exit(1)
PY

note() {
  echo "context $1 past the budget: start no new phase; finish this one, write \`Note: handoff:\` in state.md," \
    "commit, end the turn on \`Run: HANDOFF\` (or run \`/compact\`, then re-read state.md and continue)."
}

# advice: the same budget as a note that refuses nothing (the default). A refusal stopped runs nobody watched
# until the owner cleared the session; the note lets the run choose its phase boundary.
advice() {
  echo "context $1 past the budget (advice, this step runs): keep this session lean, workers do the reading." \
    "At the next phase boundary write \`Note: handoff:\` in state.md and commit, so a fresh session can resume." \
    "End on \`Run: HANDOFF\` only when someone can start that session (the owner is present, or \`Watch: on\`); else continue."
}

# strict: the owner chose the refusal (`git config agents.contextGuard strict`, or AT_CONTEXT_GUARD=strict)
strict() {
  local v="${AT_CONTEXT_GUARD:-}" cwd
  if [ -z "${v}" ]; then
    cwd=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""' 2>/dev/null)
    v=$(cd "${cwd:-.}" 2>/dev/null && git config agents.contextGuard 2>/dev/null)
  fi
  [ "${v}" = strict ]
}

context() {
  local at transcript cwd t=()
  at="$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" 2>/dev/null && pwd)/at"
  transcript=$(printf '%s' "${INPUT}" | jq -r '.transcript_path // ""' 2>/dev/null)
  cwd=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""' 2>/dev/null)
  [ -x "${at}" ] && [ -f "${transcript}" ] || return 125
  command -v timeout >/dev/null && t=(timeout 10)
  (cd "${cwd:-.}" 2>/dev/null && "${t[@]}" "${at}" run-guard context --session "${SESSION}" --transcript "${transcript}" 2>/dev/null)
}

# inflight: a row of the armed run's state.md is implementing, reviewing or fixing (a plain plan's dispatch inside a phase)
inflight() {
  local k a b
  while IFS=$'\t' read -r k a b; do
    case "${k}" in task) a="${a}/docs/tasks_manager/_runs/${b}/state.md" ;; state) ;; *) continue ;; esac
    grep -qE '^\|[^|]*\|[[:space:]]*(implementing|reviewing|fixing)[[:space:]]*\|' "${a}" 2>/dev/null && return 0
  done < "${MARKER}"
  return 1
}

if [ "${MODE}" = pre ]; then
  FILE=$(printf '%s' "${INPUT}" | jq -r '.tool_input.file_path // ""' 2>/dev/null)
  AGENT=$(printf '%s' "${INPUT}" | jq -r 'select(.tool_name == "Agent") | .tool_input.subagent_type // ""' 2>/dev/null)
  # The handoff note and the state commit name the next command (`--line "Note: handoff: ... Next: at task phase
  # start ..."`, `git commit -m '...'`, a heredoc, a patch of state.md). The command is scanned raw, a quoted --line
  # value aside, except: the added lines an apply_patch call writes to a document, and the whole-command FORMS.
  if [ "$(printf '%s' "${INPUT}" | jq -r '.tool_name // ""' 2>/dev/null)" = apply_patch ]; then
    SCAN=$(printf '%s\n' "${CMD}" | awk '
      /^\*\*\* / { doc = /^\*\*\* (Add|Update) File: .*\.(md|txt|json|yaml|yml|toml)$/ }
      !(doc && /^\+/)')
  elif ! SCAN=$(printf '%s' "${CMD}" | python3 -I -c "${FORMS}" 2>/dev/null); then
    SCAN=$(printf '%s\n' "${CMD}" | sed -E ":a;\$!{N;ba};s/(--line[[:space:]=]+)\"[^\"]*\"/\1/g;s/(--line[[:space:]=]+)'[^']*'/\1/g")
  fi
  case "${FILE}" in */_runs/*/phase-*/brief.md) ;; *)
    printf '%s\n' "${SCAN}" | grep -qE "${WORD}at[[:space:]]+task[[:space:]]+(brief|phase[[:space:]]+start)([[:space:]]|\$)|^\*\*\* (Add|Update) File: .*_runs/[^/]+/phase-[^/]+/brief\.md\$" \
      || { [ "${AGENT}" = implementer ] && ! inflight; } || exit 0 ;;
  esac
  N=$(context); rc=$?
  if [ "${rc}" -eq 0 ]; then rm -f "${MARKER}.ctx" && exit 0; fi
  if [ "${rc}" -eq 1 ] && printf '%s' "${N}" | grep -qxE '[0-9]{1,9}'; then
    printf '%s\n' "${N}" > "${MARKER}.ctx" 2>/dev/null || true
  fi
  [ -f "${MARKER}.ctx" ] || exit 0  # no count to report: the recheck failed open
  N=$(tr -cd '0-9' < "${MARKER}.ctx" 2>/dev/null | cut -c1-9)
  if strict; then
    note "${N}" >&2
    exit 2
  fi
  jq -cn --arg t "$(advice "${N}")" '{hookSpecificOutput: {hookEventName: "PreToolUse", additionalContext: $t}}'
  exit 0
fi

printf '%s\n' "${CMD}" | grep -qE "${WORD}git[[:space:]]([^;&|]*[[:space:]])?commit([[:space:]]|\$)" || exit 0
N=$(context); rc=$?
[ "${rc}" -eq 125 ] && exit 0
if [ "${rc}" -eq 0 ]; then rm -f "${MARKER}.ctx" && exit 0; fi
if [ "${rc}" -eq 1 ] && printf '%s' "${N}" | grep -qxE '[0-9]{1,9}'; then
  printf '%s\n' "${N}" > "${MARKER}.ctx" 2>/dev/null || exit 0  # no .ctx, no refusal and no HANDOFF: say nothing
elif [ -f "${MARKER}.ctx" ]; then
  N=$(tr -cd '0-9' < "${MARKER}.ctx" 2>/dev/null | cut -c1-9)
else
  exit 0
fi
jq -cn --arg t "$(note "${N}")" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $t}}'
exit 0
