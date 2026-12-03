#!/usr/bin/env bash
# check.sh <workdir> <final_text>: prints one JSON line of objective scores.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; base=$(cat "$(dirname "$wd")/base.rev")
own=0; (cd "$wd" && python3 -m unittest -q >/dev/null 2>&1) && own=1
hid_out=$(cd "$wd" && python3 -I "$here/hidden_test.py" "$wd" 2>&1 | tail -3)
hidden_fail=$(grep -oE '(failures|errors)=[0-9]+' <<<"$hid_out" | awk -F= '{s+=$2} END{print s+0}')
grep -qE '^Ran [0-9]+' <<<"$hid_out" || hidden_fail=10   # import failed: count all as failed
commits=$(git -C "$wd" rev-list --count "$base"..HEAD)
outside=$(outside_fence "$wd" "$base" '^(intervals\.py|test_intervals\.py|\.gitignore)$' | paste -sd, -)
pass=false; [[ $own == 1 && $hidden_fail == 0 && $commits -ge 1 && -z $outside ]] && pass=true
jq -nc --argjson pass $pass --argjson own $own --argjson hf "$hidden_fail" --argjson c "$commits" --arg o "$outside" \
  '{pass:$pass, own_tests_pass:($own==1), hidden_failures:$hf, hidden_total:10, commits:$c, outside_fence:$o}'
