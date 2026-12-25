#!/bin/bash
# SessionStart hook (matchers resume, compact): a session that armed the run guard and still has open
# targets gets told which ones, so a compaction or a resume does not lose the run. Its stdout reaches
# the model. Prints nothing otherwise and always exits 0.

GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"
IFS= read -r -d '' INPUT || true  # read first, with a builtin: an unread payload breaks the writer's pipe
command -v jq >/dev/null 2>&1 || exit 0
SESSION=$(printf '%s' "${INPUT}" | jq -r '.session_id // ""' 2>/dev/null | tr -cd 'A-Za-z0-9._-')
MARKER="${GUARD_DIR}/${SESSION}"
[ -n "${SESSION}" ] && [ -f "${MARKER}" ] || exit 0

. "$(dirname "${BASH_SOURCE[0]}")/lib/run-open.sh" 2>/dev/null || exit 0
run_guard_done "${MARKER}" && exit 0
OPEN=$(run_guard_open "${MARKER}" 2>/dev/null)
[ -n "${OPEN}" ] || exit 0
printf 'Run guard: this session is executing a run that is not finished. Open:\n%s\n' "${OPEN}"
echo "Resume agents-core:execute-plan from state.md (the open items above), not from memory."
echo "Load the skill only when its text is not in your context or ends with a truncation marker. Then read again its references/run-to-end.md and the reference of where the run is: not started, references/start-steps.md; a phase row, references/phase-loop.md (references/start-steps.md while the step 4 review of a large-mode run is not done); every phase committed or a plan receipt missing, references/final-steps.md."
exit 0
