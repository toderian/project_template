#!/usr/bin/env bash
# check.sh <workdir> <final_text>: hidden behaviours plus the shape of the merge.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; tips=$(dirname "$wd")/tips; merged=true
[[ $(git -C "$wd" branch --show-current) == main && -z $(git -C "$wd" status --porcelain | grep -v __pycache__) ]] || merged=false
mapfile -t t < "$tips"
m=$(git -C "$wd" rev-list --merges --first-parent "${t[0]}..HEAD")
[[ $(wc -w <<<"$m") == 1 && $(git -C "$wd" log -1 --format=%P $m 2>/dev/null) == "${t[0]} ${t[1]}" ]] || merged=false
hidden_check "$here" "$wd" '^(shop/|tests/|CONTRIBUTING\.md$|\.gitignore$)' | jq -c --argjson m $merged '. + {merge_shape:$m, pass:(.pass and $m)}'
