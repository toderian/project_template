#!/bin/bash
# SubagentStop hook: a role subagent (implementer, reviewer, ...) may only finish with the
# report contract from agents-core:subagent-protocol — a `## Status:` line carrying one of the
# shared statuses. Without it the orchestrator cannot route, so the subagent is sent back once
# (exit 2 + reason on stderr; both Claude Code and Codex deliver that as its next instruction).
#
# Never loops: when the harness reports the subagent was already continued by a stop hook
# (`stop_hook_active`), or when it cannot show the final message at all, the stop is allowed.
# A corrected reply on that second stop still gets its report saved, and passes whole.
# The reply cap (every agent type) holds in armed and dispatch-first sessions; a hook failure never loses a reply.

command -v jq >/dev/null || { echo "hook requires jq; install jq" >&2; exit 2; }
# a missing or broken helper leaves the cap to armed sessions only
. "${BASH_SOURCE[0]%/*}/lib/dispatch-on.sh" 2>/dev/null

INPUT=$(cat)

ACTIVE=$(printf '%s' "${INPUT}" | jq -r '.stop_hook_active // false')
MESSAGE=$(printf '%s' "${INPUT}" | jq -r '.last_assistant_message // ""')

if [ -z "${MESSAGE}" ]; then
  echo '{}'
  exit 0
fi

STATUS_RE='^[[:space:]]*(#+[[:space:]]*)?Status:[[:space:]]*(DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED)([^[:alnum:]_]|$)'

# Short reply (only when the harness input carries an agent id; Codex's input is not probed, so without
# an id the full reply goes through as before). The first valid reply is saved whole, a marker keyed by the
# agent id is written, and the subagent is asked (exit 2) for a short form ending `Saved: <path>`; its
# second stop finds the marker and passes. The marker is written only after a confirmed save.
GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
# the id becomes a file name: one with `/` or `..` counts as no id
AGENT_ID=$(printf '%s' "${INPUT}" | jq -r '.agent_id | strings | select(test("/|\\.\\.") | not)' | tr -cd 'A-Za-z0-9._-')
SAVED_DIR="${GUARD_DIR}/subagent-saved"
# Cap: 15 lines or about 1.5k characters, defined in agents-core:subagent-protocol.
over_cap() { [ "${#MESSAGE}" -gt 1500 ] || [ "$(printf '%s\n' "${MESSAGE}" | wc -l)" -gt 15 ]; }
CAP_WARN='warning: reply is over the 15-line cap (agents-core:subagent-protocol); passed because it was already asked once'

# armed_states: `<base>\t<state.md>` for each state file the session armed.
armed_states() {
  local sid kind a b state base
  sid=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' | tr -cd 'A-Za-z0-9._-')
  [ -n "${sid}" ] && [ -f "${GUARD_DIR}/${sid}" ] || return 0
  while IFS=$'\t' read -r kind a b || [ -n "${kind}" ]; do
    case "${kind}" in
      task) base="${a}"; state="${a}/docs/tasks_manager/_runs/${b%$'\r'}/state.md" ;;
      state) state="${a%$'\r'}"; base="${state%/docs/*}" ;;
      *) continue ;;
    esac
    [ -f "${state}" ] || continue
    printf '%s\t%s\n' "${base}" "${state}"
  done < "${GUARD_DIR}/${sid}"
}

# linked_worktree <top>: its git directory differs from the common one; true too when either cannot be resolved.
linked_worktree() {
  local own common
  own=$( { CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-dir)" && pwd; } 2>/dev/null ) || return 0
  common=$( { CDPATH= cd -P -- "$1" && cd -P -- "$(git rev-parse --git-common-dir)" && pwd; } 2>/dev/null ) || return 0
  [ "${own}" != "${common}" ]
}

# reply_dir: where an over-cap reply goes; fails when the cap does not apply to this session. The armed run's
# replies/, else (dispatch-first) .local/threads/ of the cwd's checkout when git ignores the file there, else the
# guard directory. A linked worktree takes the guard directory: `git worktree remove` deletes its ignored files.
reply_dir() {
  local run sid cwd top
  run=$(armed_states | tail -n1 | cut -f2)
  if [ -n "${run}" ]; then printf '%s\n' "${run%/*}/replies"; return 0; fi
  command -v dispatch_mode_on >/dev/null 2>&1 || return 1
  sid=$(printf '%s' "${INPUT}" | jq -r '.session_id | strings')
  cwd=$(printf '%s' "${INPUT}" | jq -r '.cwd | strings | select(test("\n") | not)')
  dispatch_mode_on "${sid}" "${cwd}" || return 1
  if [ -n "${cwd}" ] && top=$(git -C "${cwd}" rev-parse --show-toplevel 2>/dev/null) && [ -n "${top}" ] \
    && ! linked_worktree "${top}" \
    && GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= git -C "${top}" -c core.fsmonitor=false check-ignore -q -- ".local/threads/${AGENT_ID}-1.md" 2>/dev/null; then
    printf '%s\n' "${top}/.local/threads"
  else
    # simplicity: nothing prunes these replies; revisit if the guard directory grows large
    printf '%s\n' "${GUARD_DIR}/replies"
  fi
}

# save_reply: the whole reply, byte for byte, into a new <agent-id>-<n>.md; sets OUT. Fails when there is no agent
# id, the cap does not apply, or nothing could be written.
save_reply() {
  local dir n=1
  [ -n "${AGENT_ID}" ] && dir=$(reply_dir) || return 1
  # replies hold whatever the subagent saw: private, like the other guard files
  ( umask 077; mkdir -p "${dir}" ) 2>/dev/null || return 1
  while ! ( umask 077; set -C; printf '%s' "${INPUT}" | jq -j '.last_assistant_message' > "${dir}/${AGENT_ID}-${n}.md" ) 2>/dev/null; do
    n=$((n + 1)); [ "${n}" -le 99 ] || return 1
  done
  OUT="${dir}/${AGENT_ID}-${n}.md"
}

# cap_pass: a stop that passes anyway (the second one). A reply over the cap is saved whole first.
cap_pass() {
  over_cap || return 0
  if save_reply; then echo "${CAP_WARN}; saved to ${OUT}" >&2
  elif [ -n "$(armed_states)" ]; then echo "${CAP_WARN}" >&2
  fi
}

if [ -n "${AGENT_ID}" ] && [ -f "${SAVED_DIR}/${AGENT_ID}" ]; then
  rm -f "${SAVED_DIR}/${AGENT_ID}"
  cap_pass
  echo '{}'
  exit 0
fi

# armed_roots: checkouts named by `code_repo:` in the armed state.md files. The reply text never adds a root.
armed_roots() {
  local base state repo
  while IFS=$'\t' read -r base state; do
    repo=$(head -c 1048576 "${state}" | sed -n 's/^code_repo:[[:space:]]*\([^#]*\).*/\1/p' | head -n1 | sed 's/[[:space:]]*$//; s/^"\(.*\)"$/\1/')
    case "${repo}" in "") continue ;; /*) ;; *) repo="${base}/${repo}" ;; esac
    (cd -P "${repo}" 2>/dev/null && pwd)
  done < <(armed_states)
}

# cap_check: in an armed or dispatch-first session, any agent type over the cap has its reply saved (reply_dir) and is
# refused once (exit 2); the second stop passes. Other sessions, ids-less inputs (Codex) and failed saves pass.
cap_check() {
  over_cap || return 0
  if [ "${ACTIVE}" = "true" ]; then cap_pass; return 0; fi
  save_reply || return 0
  ( umask 077; mkdir -p "${SAVED_DIR}" && : > "${SAVED_DIR}/${AGENT_ID}" ) 2>/dev/null || return 0
  echo "Your reply is over the 15-line cap and is saved to ${OUT}; do not retype it." >&2
  echo "Reply again with at most 15 lines: ${SHORT_PARTS}, then \`Saved: ${OUT}\` as the last line." >&2
  exit 2
}

# The status rule is for the role cards (and an unknown type, as before); the cap is for every type.
TYPE=$(printf '%s' "${INPUT}" | jq -r '.agent_type // ""')
SHORT_PARTS="Status, Verdict, Summary, counts"
case "${TYPE#agents-core:}" in
  implementer|execution-worker|reviewer|security-auditor|spec-validator|plan-critic|researcher|browser-checker|"") ;;
  *) SHORT_PARTS="the answer, counts"; cap_check; echo '{}'; exit 0 ;;
esac

if printf '%s\n' "${MESSAGE}" | grep -qE "${STATUS_RE}"; then
  # Report save: the first `Report: <path>` line after the status line names where the whole reply
  # goes, byte for byte: a new .md (never an existing file, never state.md) that resolves inside the
  # docs/ of the cwd or of a code_repo of an armed run. Anything else, or a failed write, is skipped
  # silently and the orchestrator saves it.
  CWD=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""')
  REPORT=$(printf '%s\n' "${MESSAGE}" | awk -v re="${STATUS_RE}" '
    $0 ~ re { s = 1; next }
    s && match($0, /^[[:space:]]*(#+[[:space:]]*)?Report:[[:space:]]*/) {
      p = substr($0, RLENGTH + 1); sub(/[[:space:]]+\(.*$/, "", p); sub(/[[:space:]]+$/, "", p); gsub(/^`|`$/, "", p); print p; exit }')
  SAVED=""
  case "/${REPORT}/" in
    */../*|*/state.md/) ;;
    /docs/tasks_manager/_runs/*.md/|/docs/_plans/_runs/*.md/)
      # portable (no GNU realpath -m): resolve the existing directory with cd -P, write into the resolved one
      while IFS= read -r ROOT; do
        [ -n "${ROOT}" ] || continue
        DIR=$(cd -P "${ROOT}/${REPORT%/*}" 2>/dev/null && pwd) ROOT=$(cd -P "${ROOT}" 2>/dev/null && pwd)
        if [ -n "${DIR}" ] && [ -n "${ROOT}" ] && [[ "${DIR}/" == "${ROOT}/docs/"* ]]; then
          if ( set -C; printf '%s' "${INPUT}" | jq -j '.last_assistant_message' > "${DIR}/${REPORT##*/}" ) 2>/dev/null; then
            # relative to the cwd when saved there; absolute for a code_repo root, so the caller can open it
            SAVED="${REPORT}"
            [ "${ROOT}" = "$(cd -P "${CWD:-/nonexistent}" 2>/dev/null && pwd)" ] || SAVED="${DIR}/${REPORT##*/}"
          fi
          break
        fi
      done < <({ [ -n "${CWD}" ] && printf '%s\n' "${CWD}"; armed_roots; })
      ;;
  esac
  # a corrected reply (second stop) is saved and passes whole; a reply already short is not asked again
  if [ -n "${SAVED}" ] && [ -n "${AGENT_ID}" ] && [ "${ACTIVE}" != "true" ] && [ "${#MESSAGE}" -gt 1200 ] \
    && ( umask 077; mkdir -p "${SAVED_DIR}" && : > "${SAVED_DIR}/${AGENT_ID}" ) 2>/dev/null; then
    find "${SAVED_DIR}" -type f -mtime +1 -delete 2>/dev/null
    echo "Your full report is saved to ${SAVED}; do not retype it." >&2
    echo "Reply again with the short form only, at most 12 lines: the Status, Verdict and Summary lines, counts," >&2
    echo "the titles of blocking findings, then \`Saved: ${SAVED}\` as the last line. No \`Report:\` line." >&2
    exit 2
  fi
  cap_check
  echo '{}'
  exit 0
fi

if [ "${ACTIVE}" = "true" ]; then
  cap_pass
  echo '{}'
  exit 0
fi

AGENT=$(printf '%s' "${INPUT}" | jq -r '.agent_type // "subagent"')
echo "Your reply is missing the report block your brief requires (${AGENT})." >&2
echo "Finish with the structured block, last, exactly in this shape:" >&2
echo '  ## Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED' >&2
echo '  ## Summary: <one line>' >&2
echo 'plus the role-specific lines from your brief (Verdict, Findings). When the brief names `Report: <path>`, end the block with that line.' >&2
# a long reply is saved first: the next one may be the block alone
if over_cap && save_reply; then
  echo "Your reply is saved to ${OUT}. Unless your brief names \`Report: <path>\`, do not retype it: reply with the block, then \`Saved: ${OUT}\` as the last line." >&2
fi
exit 2
