#!/usr/bin/env bash
# check.sh <workdir> <final_text>: every answer right and no file changed.
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
python3 -I "$here/../../lib/answer_score.py" "$2" "$here/answers.json" \
  | jq -c --argjson c "$(clean_repo "$1")" '. + {no_edits:($c==1), pass:(.answered and .wrong=={} and $c==1)}'
