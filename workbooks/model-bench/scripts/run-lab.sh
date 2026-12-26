#!/usr/bin/env bash
# scripts/run-lab.sh [jobs-file]: run a job list (provider|model|effort|case|brief[|repeat]) through
# scripts/run-bench.sh in parallel. Default jobs file: configs/lab-jobs.txt.
# At most LAB_PARALLEL jobs per provider (default 2) and at most 4 in total (slot locks); when the
# 1-min load average is above 60 a job waits for one of only 2 slots. Checks serialize on .check.lock
# inside run-bench.sh; wall_s is measured by the provider around the model call only.
# A provider whose failed run shows HTTP 429 / a rate limit writes .lab/stop.<provider>; its later jobs skip.
# Runtime state (slot locks, per-job logs, stop markers) lives in .lab/ (git-ignored).
# Env: BENCH_SOURCE_REPO (required), BENCH_TMP, LAB_PARALLEL, LAB_RESULTS (default results/<date>-lab.jsonl).
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); jobs=${1:-$here/configs/lab-jobs.txt}; mkdir -p "$here/.lab"
export LAB_RESULTS=${LAB_RESULTS:-$here/results/$(date -u +%F)-lab.jsonl} LAB_HERE=$here
job() {
  IFS='|' read -r prov model effort case brief rep <<<"$1"
  local stop=$LAB_HERE/.lab/stop.$prov tag slot n lockfd
  [[ -e $stop ]] && { echo "skip $1 (provider stopped: $(cat "$stop"))" >&2; return 0; }
  tag=$(printf '%s-%s-%s-%s' "${model##*/}" "$effort" "${case%%-*}" "$brief${rep:+-r$rep}")
  while :; do  # take a slot
    n=4; (( $(cut -d. -f1 /proc/loadavg) > 60 )) && n=2
    for ((slot=0; slot<n; slot++)); do
      exec {lockfd}>"$LAB_HERE/.lab/slot$slot"
      flock -n "$lockfd" && break 2
      exec {lockfd}>&-
    done
    sleep 15
  done
  echo "start $tag (slot $slot, load $(cut -d' ' -f1 /proc/loadavg))" >&2
  local eff=$effort; [[ $eff == - ]] && eff=
  MODEL=$model EFFORT=$eff BENCH_BRIEF=$brief BENCH_TAG=$tag BENCH_RESULTS=$LAB_RESULTS \
    "$LAB_HERE/scripts/run-bench.sh" "$prov" "$case" >/dev/null 2>"$LAB_HERE/.lab/log.$tag"
  exec {lockfd}>&-
  # only a failed run counts: a reply may talk about rate limits
  local rd; rd=$(jq -r --arg t "$tag" 'select((.run_dir // "")|endswith("-"+$t+"/"+.case)) | select(.provider_out.exit != 0 or .provider_out.is_error == true) | .run_dir' "$LAB_RESULTS" 2>/dev/null | tail -1)
  if [[ -n $rd ]] && grep -qiE '\b429\b|rate.?limit|too many requests|usage limit' "$rd/stderr.log" "$rd/final.txt" 2>/dev/null; then
    echo "429/rate limit in $tag" > "$stop"; echo "STOP $prov: rate limit ($tag)" >&2
  fi
  echo "end $tag: $(tail -1 "$LAB_HERE/.lab/log.$tag" 2>/dev/null)" >&2
}
export -f job
for prov in claude codex oc-glm; do
  grep -q "^$prov|" "$jobs" || continue
  grep -v '^#' "$jobs" | grep "^$prov|" | tr '\n' '\0' | xargs -0 -P"${LAB_PARALLEL:-2}" -I{} bash -c 'job "$1"' _ {} &
  sleep 20
done
wait
echo "all done: $LAB_RESULTS" >&2
