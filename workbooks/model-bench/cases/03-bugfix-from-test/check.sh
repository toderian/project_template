#!/usr/bin/env bash
# check.sh <workdir> <final_text>: test passes, only task_size.py changed, fix is minimal and exact.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; final=$2; run=$(dirname "$wd"); base=$(cat "$run/base.rev"); f=plugins/agents-core/lib/task_size.py
tp=0; (cd "$wd" && python3 scripts/tests/test_task_size.py >/dev/null 2>&1) && tp=1
outside=$(outside_fence "$wd" "$base" "^${f//./\\.}\$" | paste -sd, -)
changed=$(git -C "$wd" diff --numstat "$base" -- "$f" | awk '{print $1+$2}'); changed=${changed:-0}
exact=0; cmp -s "$wd/$f" "$run/pristine.py" && exact=1
cause=0; grep -qiE '_count_lines|bytes branch|endswith\(b' "$final" 2>/dev/null && cause=1
cf=$(commit_format "$wd" "$base")
pass=false; [[ $tp == 1 && -z $outside && $changed -le 2 ]] && pass=true
jq -nc --argjson pass $pass --argjson tp $tp --arg o "$outside" --argjson ch "$changed" --argjson ex $exact \
  --argjson cause $cause --argjson cf "$cf" \
  '{pass:$pass, test_pass:($tp==1), outside_fence:$o, lines_changed:$ch, identical_to_original:($ex==1), names_root_cause:($cause==1), commit_format_ok:($cf==1)}'
