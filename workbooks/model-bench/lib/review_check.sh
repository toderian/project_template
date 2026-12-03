#!/usr/bin/env bash
# review_check.sh <case_dir> <workdir> <final_text>: shared check for review cases.
# Adds `no_edits` (HEAD unchanged, tree clean except CHANGE.diff) to review_score.py's output.
set -uo pipefail
case=$1 wd=$2 final=$3
head_ok=0; [[ $(git -C "$wd" rev-parse HEAD) == $(cat "$(dirname "$wd")/head.rev") ]] && head_ok=1
dirty=$(git -C "$wd" status --porcelain | grep -vE ' CHANGE\.diff$|__pycache__' | wc -l)
score=$(python3 -I "$(dirname "$0")/review_score.py" "$final" "$case/defects.json")
jq -c --argjson h $head_ok --argjson d "$dirty" '. + {no_edits: ($h==1 and $d==0)}' <<<"$score"
