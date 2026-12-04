#!/bin/bash
# SubagentStop hook: a role subagent (implementer, reviewer, ...) may only finish with the
# report contract from agents-core:subagent-protocol — a `## Status:` line carrying one of the
# shared statuses. Without it the orchestrator cannot route, so the subagent is sent back once
# (exit 2 + reason on stderr; both Claude Code and Codex deliver that as its next instruction).
#
# Never loops: when the harness reports the subagent was already continued by a stop hook
# (`stop_hook_active`), or when it cannot show the final message at all, the stop is allowed.
# A corrected reply on that second stop still gets its report saved, and passes whole.

command -v jq >/dev/null || { echo "hook requires jq; install jq" >&2; exit 2; }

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
AGENT_ID=$(printf '%s' "${INPUT}" | jq -r '.agent_id // ""' | tr -cd 'A-Za-z0-9._-')
SAVED_DIR="${GUARD_DIR}/subagent-saved"
if [ -n "${AGENT_ID}" ] && [ -f "${SAVED_DIR}/${AGENT_ID}" ]; then
  rm -f "${SAVED_DIR}/${AGENT_ID}"
  echo '{}'
  exit 0
fi

# armed_roots: checkouts named by `code_repo:` in the state.md files the session armed in run-guard.
# The reply text never adds a root.
armed_roots() {
  local sid marker kind a b state base repo
  sid=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' | tr -cd 'A-Za-z0-9._-')
  marker="${GUARD_DIR}/${sid}"
  [ -n "${sid}" ] && [ -f "${marker}" ] || return 0
  while IFS=$'\t' read -r kind a b || [ -n "${kind}" ]; do
    case "${kind}" in
      task) base="${a}"; state="${a}/docs/tasks_manager/_runs/${b%$'\r'}/state.md" ;;
      state) state="${a%$'\r'}"; base="${state%/docs/*}" ;;
      *) continue ;;
    esac
    [ -f "${state}" ] || continue
    repo=$(head -c 1048576 "${state}" | sed -n 's/^code_repo:[[:space:]]*\([^#]*\).*/\1/p' | head -n1 | sed 's/[[:space:]]*$//; s/^"\(.*\)"$/\1/')
    case "${repo}" in "") continue ;; /*) ;; *) repo="${base}/${repo}" ;; esac
    (cd -P "${repo}" 2>/dev/null && pwd)
  done < "${marker}"
}

if printf '%s\n' "${MESSAGE}" | grep -qE "${STATUS_RE}"; then
  # Report save: the first `Report: <path>` line after the status line names where the whole reply
  # goes, byte for byte: a new .md (never an existing file, never state.md) that resolves inside the
  # docs/ of the cwd or of a code_repo of an armed run. Anything else, or a failed write, is skipped
  # silently and the orchestrator saves it.
  CWD=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""')
  REPORT=$(printf '%s\n' "${MESSAGE}" | awk -v re="${STATUS_RE}" '
    $0 ~ re { s = 1; next }
    s && match($0, /^[[:space:]]*(#+[[:space:]]*)?Report:[[:space:]]*/) {
      p = substr($0, RLENGTH + 1); sub(/[[:space:]]+$/, "", p); gsub(/^`|`$/, "", p); print p; exit }')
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
    && mkdir -p "${SAVED_DIR}" 2>/dev/null && : > "${SAVED_DIR}/${AGENT_ID}" 2>/dev/null; then
    find "${SAVED_DIR}" -type f -mtime +1 -delete 2>/dev/null
    echo "Your full report is saved to ${SAVED}; do not retype it." >&2
    echo "Reply again with the short form only, at most 12 lines: the Status, Verdict and Summary lines, counts," >&2
    echo "the titles of blocking findings, then \`Saved: ${SAVED}\` as the last line. No \`Report:\` line." >&2
    exit 2
  fi
  echo '{}'
  exit 0
fi

if [ "${ACTIVE}" = "true" ]; then
  echo '{}'
  exit 0
fi

AGENT=$(printf '%s' "${INPUT}" | jq -r '.agent_type // "subagent"')
echo "Your reply is missing the report block your brief requires (${AGENT})." >&2
echo "Finish with the structured block, last, exactly in this shape:" >&2
echo '  ## Status: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED' >&2
echo '  ## Summary: <one line>' >&2
echo 'plus the role-specific lines from your brief (Verdict, Findings). When the brief names `Report: <path>`, end the block with that line.' >&2
exit 2
