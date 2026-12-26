#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
# Git hooks export repository-local settings such as GIT_DIR and GIT_INDEX_FILE.
# Let each command discover its repository from its working directory, including test fixtures.
git_local_vars="$(git rev-parse --local-env-vars)"
while IFS= read -r name; do
  unset "$name"
done <<< "$git_local_vars"
# The suite runs from agent sessions too. Their session and supervisor variables would make
# `at sup` treat each fixture as that session (no chat token in the fixture HOME, so refused).
# Tests that need one set it themselves.
unset CLAUDE_CODE_SESSION_ID AGENTS_SUPERVISOR AGENTS_SUP_TASK AGENTS_SUP_TOPIC CODEX_IN_TURN CLAUDE_COORDINATOR
python3 scripts/build.py --check
# Inside the release test (test-release.sh releases a throwaway copy of this tree) the suite has
# already run once on the same files, in the run that started the test. A release changes only the
# version keys, which build.py --check covers, so the nested releases stop here: one suite pass
# per release, not three.
if [[ -n "${AT_RELEASE_TEST:-}" ]]; then
  echo "run-all: ok (release test: build check only)"
  exit 0
fi
# The steps below do not share state (each works in its own temporary directory), so they run side
# by side: the suite takes as long as its slowest step, not the sum. Output is printed per step, in
# this order, when all have ended. AT_TEST_SERIAL=1 runs them one after another.
# Set AT_TEST_JOBS=1..16 to run independent Python suites in bounded batches. Other steps run
# alone so a competing test process cannot consume their fixture deadlines. Serial mode wins.
# test_task_run.py is the slowest file and is listed per test class; the check below fails the suite
# when a class is added there and not here.
RUN_CLASSES="$(grep -oE '^class [A-Za-z0-9_]+' scripts/tests/test_task_run.py | cut -d' ' -f2 | sort | tr '\n' ' ')"
if [[ "$RUN_CLASSES" != "FixWave Lanes Marks ReviewConvergence TaskRun " ]]; then
  echo "run-all: test_task_run.py classes are '$RUN_CLASSES': update STEPS in run-all.sh" >&2
  exit 1
fi
STEPS=(
  "bash scripts/tests/test-run-all-hook.sh"
  "python3 scripts/tests/test_codex_compat.py"
  "python3 scripts/tests/test_codex_continuity.py"
  "for p in plugins/*/; do claude plugin validate \"\$p\" >/dev/null || exit 1; done; claude plugin validate . >/dev/null"
  "bash plugins/agents-core/hooks/tests/test-hooks.sh"
  "python3 scripts/tests/test_sync_todo_ledgers.py"
  "python3 scripts/tests/test_context_profile.py"
  "python3 scripts/tests/test_task_brief.py"
  "python3 scripts/tests/test_task_state.py"
  "python3 scripts/tests/test_task_phase.py"
  "python3 scripts/tests/test_maintenance_check.py"
  "python3 scripts/tests/test_review_policy.py"
  "python3 scripts/tests/test_review_trace.py"
  "python3 scripts/tests/test_study_spend.py"
  "python3 scripts/tests/test_token_patterns.py"
  "python3 scripts/tests/test_session_spend.py"
  "python3 scripts/tests/test_task_provider_profile.py"
  "python3 scripts/tests/test_oc_glm.py"
  "python3 scripts/tests/test_rulings.py"
  "python3 scripts/tests/test_repo_reach.py"
  "python3 scripts/tests/test_task_run.py TaskRun"
  "python3 scripts/tests/test_task_run.py ReviewConvergence"
  "python3 scripts/tests/test_task_run.py Marks"
  "python3 scripts/tests/test_task_run.py Lanes"
  "python3 scripts/tests/test_task_run.py FixWave"
  "python3 scripts/tests/test_run_watch.py"
  "python3 scripts/tests/test_lease.py"
  "python3 scripts/tests/test_check.py"
  "python3 scripts/tests/test_pr_flow.py"
  "python3 scripts/tests/test_worktrees.py"
  "python3 scripts/tests/test_sessions.py"
  "python3 scripts/tests/test_git_rules.py"
  "python3 scripts/tests/test_sup_state.py"
  "python3 scripts/tests/test_sup_event.py"
  "python3 scripts/tests/test_sup_land.py"
  "python3 scripts/tests/test_sup_guard.py"
  "python3 scripts/tests/test_sup_ask.py"
  "python3 scripts/tests/test_translation_decision.py"
  "python3 scripts/tests/test_sup_digest.py"
  "python3 scripts/tests/test_sup_tick.py"
  "python3 scripts/tests/test_sup_watch.py"
  "python3 scripts/tests/test_sup_workers.py"
  "python3 scripts/tests/test_sup_topics.py"
  "python3 scripts/tests/test_sup_flow.py"
  "python3 scripts/tests/test_maintenance_queue.py"
  "python3 scripts/tests/test_task_size.py"
  "python3 scripts/tests/test_model_policy.py"
  "python3 scripts/tests/test_task_report.py"
  "python3 scripts/tests/test_native_usage.py"
  "python3 scripts/tests/test_translation_usage.py"
  "python3 scripts/tests/test_task_usage_distribution.py"
  "python3 scripts/tests/test_task_usage_compaction.py"
  "python3 scripts/tests/test_design_tree.py"
  "python3 scripts/tests/test_explore.py"
  "python3 scripts/tests/test_skill_commands.py"
  "bash scripts/tests/test-at.sh"
  "bash scripts/tests/test-codex-live.sh"
)
STEP_LOGS="$(mktemp -d)"
trap 'rm -rf "$STEP_LOGS"' EXIT
STEP_PIDS=()
FAILED_STEPS=0
finish_batch() {
  local i rc
  for i in "${!STEP_PIDS[@]}"; do
    rc=0; wait "${STEP_PIDS[$i]}" || rc=$?
    cat "$STEP_LOGS/$i.log"
    if [[ "$rc" != 0 ]]; then
      echo "run-all: FAILED (exit $rc): ${STEPS[$i]}" >&2
      FAILED_STEPS=$((FAILED_STEPS + 1))
    fi
  done
  STEP_PIDS=()
}

can_share_batch() {
  [[ "$1" == "python3 scripts/tests/"* ]] || return 1
  case "${1#python3 scripts/tests/}" in
    test_sync_todo_ledgers.py|test_task_brief.py|test_review_policy.py|test_review_trace.py|\
    test_sup_land.py|test_sup_ask.py|test_sup_digest.py|test_sup_topics.py|\
    test_task_size.py|test_model_policy.py|test_task_report.py|test_native_usage.py|test_task_usage_distribution.py|\
    test_task_usage_compaction.py|test_context_profile.py|test_design_tree.py|test_explore.py|test_skill_commands.py) return 0 ;;
    *) return 1 ;;
  esac
}

if [[ -z "${AT_TEST_SERIAL:-}" && ${AT_TEST_JOBS+x} && ! "${AT_TEST_JOBS:-}" =~ ^([1-9]|1[0-6])$ ]]; then
  echo "run-all: AT_TEST_JOBS must be an integer from 1 to 16" >&2
  exit 2
fi
for i in "${!STEPS[@]}"; do
  if [[ -n "${AT_TEST_SERIAL:-}" ]]; then
    bash -c "${STEPS[$i]}"
    continue
  fi
  if [[ -n "${AT_TEST_JOBS:-}" ]] && ! can_share_batch "${STEPS[$i]}"; then
    finish_batch
    limit=1
  else
    limit=${AT_TEST_JOBS:-${#STEPS[@]}}
  fi
  bash -c "${STEPS[$i]}" >"$STEP_LOGS/$i.log" 2>&1 &
  STEP_PIDS[$i]=$!
  if (( ${#STEP_PIDS[@]} >= limit )); then finish_batch; fi
done
finish_batch
[[ "$FAILED_STEPS" == 0 ]]
# The full release test cuts releases of a copy of this tree and checks the rollback paths. It runs
# when a file it covers differs from HEAD, and at every real release (release.sh sets
# AT_RELEASE_TEST_FULL=1); otherwise only the dry-run half runs.
RELEASE_FILES=(scripts/release.sh scripts/build.py scripts/tests/test-release.sh scripts/tests/run-all.sh)
if [[ -z "${AT_RELEASE_TEST_FULL:-}" ]] && git diff --quiet HEAD -- "${RELEASE_FILES[@]}"; then
  export AT_RELEASE_TEST_FULL=0
fi
bash scripts/tests/test-release.sh
echo "run-all: ok"
