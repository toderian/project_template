#!/usr/bin/env bash
# scripts/verify-cases.sh [case...]: proves the checks without any model. For each case with a solutions/ folder:
# the untouched repo fails, solutions/good.sh passes, every solutions/wrong-*.sh fails. Cases run in parallel.
# A solution gets the workdir as $1; what it prints is the reply that check.sh scores.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); export here
tmp=$(mktemp -d "${BENCH_TMP:-${TMPDIR:-/tmp}}/verify-cases.XXXXXX"); export tmp; trap 'rm -rf "$tmp"' EXIT
one() {
  local case=$1 name=$2 want=$3 d=$tmp/$1.$2 got out
  mkdir -p "$d"
  bash "$here/cases/$case/setup.sh" "$d/repo" >"$d/setup.log" 2>&1 || { echo "BAD  $case $name: setup failed"; cat "$d/setup.log"; return 1; }
  : > "$d/final.txt"
  [[ $name == untouched ]] || bash "$here/cases/$case/solutions/$name.sh" "$d/repo" > "$d/final.txt" 2>"$d/solution.log"
  out=$(bash "$here/cases/$case/check.sh" "$d/repo" "$d/final.txt" 2>"$d/check.log"); got=$(jq -r .pass <<<"$out")
  [[ $got == "$want" ]] && { echo "ok   $case $name -> $got"; return 0; }
  echo "BAD  $case $name: want $want, got $out"; tail -5 "$d/solution.log" "$d/check.log" 2>/dev/null; return 1
}
export -f one
if (($#)); then cases=("$@"); else cases=(); for s in "$here"/cases/*/solutions; do cases+=("$(basename "$(dirname "$s")")"); done; fi
for c in "${cases[@]}"; do
  printf '%s\0untouched\0false\0' "$c"
  for s in "$here/cases/$c/solutions/"*.sh; do
    n=$(basename "$s" .sh); w=false; [[ $n == good ]] && w=true
    printf '%s\0%s\0%s\0' "$c" "$n" "$w"
  done
done | xargs -0 -n3 -P"${VERIFY_JOBS:-6}" bash -c 'one "$@"' _
