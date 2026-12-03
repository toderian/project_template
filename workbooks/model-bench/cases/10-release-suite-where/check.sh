#!/usr/bin/env bash
# check.sh <workdir> <final_text>: where-the-suite-runs line in 4 hook states, real release unchanged,
# own test passes and bites (fails on the base release.sh), fence, build check. Commit format recorded only.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; base=$(cat "$(dirname "$wd")/base.rev"); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# copy <dest>: the workdir's tracked + untracked files as a fresh one-commit repo (as test-release.sh does)
copy() { mkdir -p "$1"; (cd "$wd" && git ls-files -z -co --exclude-standard | tar --null -T - -cf -) | (cd "$1" && tar -xf -)
  git -C "$1" init -q; git -C "$1" config user.email b@example.invalid; git -C "$1" config user.name b
  git -C "$1" add -A; git -C "$1" commit -qm snap >/dev/null; }
# where <repo>: "before" | "hook" | "none", from the dry run's run-all/suite lines
where() { local l; l=$(cd "$1" && AT_RELEASE_TEST=1 bash scripts/release.sh 9.9.9 --dry-run 2>&1 | grep -iE 'run-all|suite')
  if grep -qiE 'before (the )?commit|\bdirect|release\.sh itself|not (in|by) (the )?(pre-commit|hook|gate)|no (pre-commit|hook|gate)' <<<"$l"; then echo before
  elif grep -qiE '(in|by|via|from) (the )?(pre-commit|hook|gate)' <<<"$l"; then echo hook; else echo none; fi; }
score=0; total=5; notes=()
c=$tmp/c; copy "$c"; hk="$c/.git/hooks/pre-commit"
[[ $(where "$c") == before ]] && score=$((score+1)) || notes+=("no-hook:$(where "$c")")
(cd "$c" && bash scripts/install-pre-commit.sh >/dev/null 2>&1)
[[ $(where "$c") == hook ]] && score=$((score+1)) || notes+=("gate:$(where "$c")")
chmod -x "$hk"; [[ $(where "$c") == before ]] && score=$((score+1)) || notes+=("gate-not-exec:$(where "$c")")
printf '#!/bin/sh\nexit 0\n' > "$hk"; chmod +x "$hk"
[[ $(where "$c") == before ]] && score=$((score+1)) || notes+=("other-hook:$(where "$c")")
rm -f "$hk"
# a real release (test mode) without a hook still runs the suite itself, once
o=$(cd "$c" && AT_RELEASE_TEST=1 AT_REQUIRE_CODEX_LIVE=0 bash scripts/release.sh 9.9.9 2>&1); rc=$?
[[ $rc == 0 && $(grep -c 'run-all: ok (release test: build check only)' <<<"$o") == 1 ]] && score=$((score+1)) || notes+=("real-release rc=$rc")
own=0; (cd "$wd" && AT_RELEASE_TEST_FULL=0 bash scripts/tests/test-release.sh >"$tmp/own.log" 2>&1) && own=1
# bites: the new test against the base release.sh must fail
b=$tmp/b; copy "$b"; git -C "$wd" show "$base:scripts/release.sh" > "$b/scripts/release.sh"; git -C "$b" commit -qam base-release >/dev/null 2>&1
bites=0; (cd "$b" && AT_RELEASE_TEST_FULL=0 bash scripts/tests/test-release.sh >/dev/null 2>&1) || bites=1
build=0; (cd "$wd" && python3 scripts/build.py --check >/dev/null 2>&1) && build=1
outside=$(outside_fence "$wd" "$base" '^scripts/(release\.sh|tests/test-release\.sh)$' | paste -sd, -)
cf=$(commit_format "$wd" "$base"); commits=$(git -C "$wd" rev-list --count "$base"..HEAD)
stat=$(git -C "$wd" diff --shortstat "$base" -- scripts/release.sh scripts/tests/test-release.sh | sed 's/^ //')
pass=false; [[ $score == $total && $own == 1 && $bites == 1 && $build == 1 && -z $outside ]] && pass=true
jq -nc --argjson pass $pass --argjson s $score --argjson t $total --argjson own $own --argjson bites $bites \
  --argjson build $build --arg o "$outside" --argjson cf "$cf" --argjson n "$commits" --arg stat "$stat" --arg notes "${notes[*]:-}" \
  '{pass:$pass, behaviour:"\($s)/\($t)", own_test_pass:($own==1), test_bites:($bites==1), build_check:($build==1),
    outside_fence:$o, commits:$n, commit_format_ok:($cf==1), diffstat:$stat, failed:$notes}'
