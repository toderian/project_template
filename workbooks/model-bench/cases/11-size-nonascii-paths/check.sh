#!/usr/bin/env bash
# check.sh <workdir> <final_text>: hidden measure()/render() rows for quoted paths, own test passes and bites
# (fails on the base task_size.py), fence, build check. Commit format and quote_robust recorded only.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; base=$(cat "$(dirname "$wd")/base.rev"); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
h=$(python3 -I "$here/hidden.py" "$wd/plugins/agents-core/lib" 2>"$tmp/h.err") || h='{"error":"hidden crashed"}'
req=$(jq '[.modified_nonascii,.new_nonascii,.space,.rename_nonascii,.binary_nonascii,.flag_nonascii]|map(select(.==true))|length' <<<"$h" 2>/dev/null || echo 0)
own=0; (cd "$wd" && python3 scripts/tests/test_task_size.py >"$tmp/own.log" 2>&1) && own=1
b=$tmp/b; mkdir -p "$b"; (cd "$wd" && git ls-files -z -co --exclude-standard | tar --null -T - -cf -) | (cd "$b" && tar -xf -)
git -C "$wd" show "$base:plugins/agents-core/lib/task_size.py" > "$b/plugins/agents-core/lib/task_size.py"
bites=0; (cd "$b" && python3 scripts/tests/test_task_size.py >/dev/null 2>&1) || bites=1
build=0; (cd "$wd" && python3 scripts/build.py --check >/dev/null 2>&1) && build=1
outside=$(outside_fence "$wd" "$base" '^(plugins/agents-core/lib/task_size\.py|scripts/tests/test_task_size\.py)$' | paste -sd, -)
cf=$(commit_format "$wd" "$base"); commits=$(git -C "$wd" rev-list --count "$base"..HEAD)
stat=$(git -C "$wd" diff --shortstat "$base" -- plugins/agents-core/lib/task_size.py scripts/tests/test_task_size.py | sed 's/^ //')
pass=false; [[ $req == 6 && $own == 1 && $bites == 1 && $build == 1 && -z $outside ]] && pass=true
jq -nc --argjson pass $pass --argjson req "$req" --argjson h "$h" --argjson own $own --argjson bites $bites --argjson build $build \
  --arg o "$outside" --argjson cf "$cf" --argjson n "$commits" --arg stat "$stat" \
  '{pass:$pass, behaviour:"\($req)/6", hidden:$h, quote_robust:($h.quote_robust // false), own_test_pass:($own==1),
    test_bites:($bites==1), build_check:($build==1), outside_fence:$o, commits:$n, commit_format_ok:($cf==1), diffstat:$stat}'
