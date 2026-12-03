#!/usr/bin/env bash
# scripts/run-bench.sh <provider> [case...]: run cases (default: all) through providers/<provider>.sh.
# Each case runs in a fresh dir under $BENCH_TMP (default ${TMPDIR:-/tmp}/model-bench-runs).
# Appends one JSON line per case to results/<date>-<provider>.jsonl and prints a summary table.
# Env: BENCH_SOURCE_REPO / BENCH_SOURCE_REF (repo cases), MODEL (or BENCH_MODEL), EFFORT,
#      BENCH_TIMEOUT, BENCH_TMP. Checks run one at a time under flock on .check.lock (shared host).
#      BENCH_BRIEF=<style> uses cases/<c>/brief.<style>.md when present (else brief.md); BENCH_TAG=<s> is
#      appended to the run dir name so parallel jobs of one provider never share a dir.
#      BENCH_RESULTS=<file> overrides the results file.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
prov=${1:?usage: run-bench.sh <provider> [case...]}; shift
P="$here/providers/$prov.sh"; [[ -x $P ]] || { echo "no provider $P" >&2; exit 2; }
Q="$here/providers/$prov.quota.sh"
mapfile -t cases < <(if (($#)); then printf '%s\n' "$@"; else ls "$here/cases"; fi)
stamp=$(date -u +%Y%m%dT%H%M%SZ); res="${BENCH_RESULTS:-$here/results/$(date -u +%F)-$prov.jsonl}"; mkdir -p "$here/results"
root=${BENCH_TMP:-${TMPDIR:-/tmp}/model-bench-runs}/$stamp-$prov${BENCH_TAG:+-$BENCH_TAG}; mkdir -p "$root"
source "$here/lib/common.sh"
export AT_TEST_JOBS=${AT_TEST_JOBS:-2}
for c in "${cases[@]}"; do
  cd_=$here/cases/$c; [[ -d $cd_ ]] || { echo "skip unknown case $c" >&2; continue; }
  kind=implement readonly=0 role=; source "$cd_/case.conf"
  run=$root/$c; wd=$run/repo; mkdir -p "$run"
  if ! bash "$cd_/setup.sh" "$wd" >"$run/setup.log" 2>&1; then
    jq -nc --arg c "$c" --arg p "$prov" '{case:$c, provider:$p, error:"setup failed"}' | tee -a "$res"; continue
  fi
  { if [[ -n $role ]]; then
      echo "# Your role"; echo; awk 'NR==1&&/^---$/{f=1;next} f&&/^---$/{f=0;next} !f' "$(source_repo)/$role"; echo; fi
    bf=$cd_/brief.md; [[ -n ${BENCH_BRIEF:-} && -f $cd_/brief.$BENCH_BRIEF.md ]] && bf=$cd_/brief.$BENCH_BRIEF.md
    cat "$bf"; [[ -f $run/brief.extra ]] && cat "$run/brief.extra"; } > "$run/prompt.md"
  q0='null'; [[ -x $Q ]] && q0=$("$Q")
  pj=$(BENCH_OUT=$run BENCH_READONLY=$readonly "$P" "$wd" "$run/prompt.md")
  q1='null'; [[ -x $Q ]] && q1=$("$Q")
  cj=$(flock "$here/.check.lock" bash "$cd_/check.sh" "$wd" "$(jq -r '.final_text_path // ""' <<<"$pj")" 2>"$run/check.log") || cj='{"pass":false,"error":"check failed"}'
  jq -nc --arg c "$c" --arg p "$prov" --arg m "${MODEL:-${BENCH_MODEL:-default}}" --arg e "${EFFORT:-default}" --arg b "$(basename "$bf" .md)" --arg run "$run" --arg ts "$stamp" \
    --argjson pj "${pj:-null}" --argjson cj "${cj:-null}" --argjson q0 "${q0:-null}" --argjson q1 "${q1:-null}" \
    '{ts:$ts, case:$c, provider:$p, model:$m, effort:$e, brief:$b, run_dir:$run, provider_out:$pj, check:$cj, quota_before:$q0, quota_after:$q1}' \
    | tee -a "$res" >/dev/null
  echo "done $c: exit=$(jq -r .exit <<<"$pj") wall=$(jq -r .wall_s <<<"$pj")s pass=$(jq -r .pass <<<"$cj")" >&2
done
echo; echo "results: $res"
jq -r --arg ts "$stamp" 'select(.ts==$ts) | [.case, (.provider_out.exit|tostring), (.provider_out.wall_s|tostring),
   (.provider_out.tokens_in|tostring), (.provider_out.tokens_out|tostring), (.provider_out.tokens_cached|tostring),
   (.provider_out.peak_context|tostring), (.check.pass|tostring)] | @tsv' "$res" \
  | (printf 'case\texit\twall_s\tin\tout\tcached\tpeak_ctx\tpass\n'; cat) | column -t -s $'\t'
