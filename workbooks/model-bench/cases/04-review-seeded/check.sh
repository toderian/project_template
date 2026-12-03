#!/usr/bin/env bash
# check.sh <workdir> <final_text>
here=$(cd "$(dirname "$0")" && pwd)
out=$(bash "$here/../../lib/review_check.sh" "$here" "$1" "$2")
jq -c '. + {pass: (.format_ok and .no_edits and .defects_blocking=="4/4" and .false_positives==0 and .verdict=="FAIL")}' <<<"$out"
