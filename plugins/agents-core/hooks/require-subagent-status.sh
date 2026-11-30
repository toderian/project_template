#!/bin/bash
# SubagentStop hook: a role subagent (implementer, reviewer, ...) may only finish with the
# report contract from agents-core:subagent-protocol — a `## Status:` line carrying one of the
# shared statuses. Without it the orchestrator cannot route, so the subagent is sent back once
# (exit 2 + reason on stderr; both Claude Code and Codex deliver that as its next instruction).
#
# Never loops: when the harness reports the subagent was already continued by a stop hook
# (`stop_hook_active`), or when it cannot show the final message at all, the stop is allowed.
# A corrected reply on that second stop still gets its report saved.

command -v jq >/dev/null || { echo "hook requires jq; install jq" >&2; exit 2; }

INPUT=$(cat)

ACTIVE=$(printf '%s' "${INPUT}" | jq -r '.stop_hook_active // false')
MESSAGE=$(printf '%s' "${INPUT}" | jq -r '.last_assistant_message // ""')

if [ -z "${MESSAGE}" ]; then
  echo '{}'
  exit 0
fi

STATUS_RE='^[[:space:]]*(#+[[:space:]]*)?Status:[[:space:]]*(DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED)([^[:alnum:]_]|$)'
if printf '%s\n' "${MESSAGE}" | grep -qE "${STATUS_RE}"; then
  # Report save: the first `Report: <path>` line after the status line names where the whole reply
  # goes, byte for byte: a new .md (never an existing file, never state.md) that resolves inside the
  # cwd's docs/. Anything else, or a failed write, is skipped silently and the orchestrator saves it.
  CWD=$(printf '%s' "${INPUT}" | jq -r '.cwd // ""')
  REPORT=$(printf '%s\n' "${MESSAGE}" | awk -v re="${STATUS_RE}" '
    $0 ~ re { s = 1; next }
    s && match($0, /^[[:space:]]*(#+[[:space:]]*)?Report:[[:space:]]*/) {
      p = substr($0, RLENGTH + 1); sub(/[[:space:]]+$/, "", p); gsub(/^`|`$/, "", p); print p; exit }')
  case "/${REPORT}/" in
    */../*|*/state.md/) ;;
    /docs/tasks_manager/_runs/*.md/|/docs/_plans/_runs/*.md/)
      # portable (no GNU realpath -m): resolve the existing directory with cd -P, write into the resolved one
      DIR=$(cd -P "${CWD}/${REPORT%/*}" 2>/dev/null && pwd) ROOT=$(cd -P "${CWD}" 2>/dev/null && pwd)
      if [ -n "${CWD}" ] && [ -n "${DIR}" ] && [ -n "${ROOT}" ] && [[ "${DIR}/" == "${ROOT}/docs/"* ]]; then
        ( set -C; printf '%s' "${INPUT}" | jq -j '.last_assistant_message' > "${DIR}/${REPORT##*/}" ) 2>/dev/null
      fi ;;
  esac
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
