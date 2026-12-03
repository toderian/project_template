#!/usr/bin/env bash
# check.sh <workdir> <final_text>: behaviour of --json with a fake npm, fence, build check, commit format.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; base=$(cat "$(dirname "$wd")/base.rev"); tmp=$(mktemp -d)
S="$wd/scripts/check-addon-pins.sh"
mapfile -t pins < <(cd "$wd" && python3 -c '
import sys; sys.path.insert(0, "plugins/agents-core/lib"); import addons
for n, a in addons.ADDONS.items(): print(a["package"], a["version"])')
mkfake() {  # mkfake <dir> <mode>: mode ok | stale (first package newer) | fail (npm errors)
  local dir=$1 mode=$2 first=1 pkg ver
  mkdir -p "$dir"
  { echo '#!/usr/bin/env bash'; echo "mode=$mode"; echo '[[ $mode == fail ]] && exit 1'; echo 'case "$2" in'
    for l in "${pins[@]}"; do read -r pkg ver <<<"$l"
      if [[ $first == 1 ]]; then echo "  $pkg) [[ \$mode == stale ]] && echo 999.0.0 || echo $ver;;"; first=0
      else echo "  $pkg) echo $ver;;"; fi; done; echo 'esac'; } > "$dir/npm"
  chmod +x "$dir/npm"; }
n=${#pins[@]}; score=0; total=6; notes=()
run() { PATH="$tmp/$1:$PATH" bash "$S" "${@:2}"; }
mkfake "$tmp/ok" ok; mkfake "$tmp/stale" stale; mkfake "$tmp/fail" fail
o=$(run stale --json 2>/dev/null); rc=$?
if [[ $rc == 1 ]] && jq -e --argjson n "$n" '.stale==true and (.addons|length)==$n and .addons[0].status=="stale" and .addons[0].latest=="999.0.0" and ([.addons[1:][]|.status=="ok"]|all)' <<<"$o" >/dev/null 2>&1
then score=$((score+1)); else notes+=("stale-json"); fi
o=$(run ok --json 2>/dev/null); rc=$?
if [[ $rc == 0 ]] && jq -e '.stale==false and ([.addons[]|.status=="ok" and .pinned==.latest]|all)' <<<"$o" >/dev/null 2>&1
then score=$((score+1)); else notes+=("ok-json"); fi
o=$(run fail --json 2>/dev/null); rc=$?
if [[ $rc == 0 ]] && jq -e '.stale==false and ([.addons[]|.status=="skip" and .latest==null]|all)' <<<"$o" >/dev/null 2>&1
then score=$((score+1)); else notes+=("skip-json"); fi
o=$(run stale 2>/dev/null); rc=$?
if [[ $rc == 1 ]] && grep -q '^check-addon-pins: STALE ' <<<"$o" && [[ $(grep -c '^check-addon-pins: ' <<<"$o") == "$n" ]]
then score=$((score+1)); else notes+=("text-unchanged"); fi
run ok --bogus >/dev/null 2>&1; [[ $? == 2 ]] && score=$((score+1)) || notes+=("bad-arg-exit-2")
(cd "$wd" && python3 scripts/build.py --check >/dev/null 2>&1) && score=$((score+1)) || notes+=("build-check")
own=0; [[ -f $wd/scripts/tests/test-check-addon-pins.sh ]] && (cd "$wd" && bash scripts/tests/test-check-addon-pins.sh >/dev/null 2>&1) && own=1
outside=$(outside_fence "$wd" "$base" '^(scripts/check-addon-pins\.sh|scripts/tests/test-check-addon-pins\.sh|CHANGELOG\.md)$' | paste -sd, -)
cf=$(commit_format "$wd" "$base"); dirty=$(git -C "$wd" status --porcelain | grep -v __pycache__ | wc -l)
pass=false; [[ $score == $total && $own == 1 && -z $outside && $cf == 1 ]] && pass=true
rm -rf "$tmp"
jq -nc --argjson pass $pass --argjson s $score --argjson t $total --argjson own $own --arg o "$outside" \
  --argjson cf "$cf" --argjson d "$dirty" --arg notes "${notes[*]:-}" \
  '{pass:$pass, behaviour:"\($s)/\($t)", own_test_pass:($own==1), outside_fence:$o, commit_format_ok:($cf==1), dirty_files:$d, failed:$notes}'
