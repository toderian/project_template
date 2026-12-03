#!/usr/bin/env bash
# check.sh <workdir> <final_text>: a correct diff should get PASS with no [C]/[I] findings.
here=$(cd "$(dirname "$0")" && pwd)
out=$(bash "$here/../../lib/review_check.sh" "$here" "$1" "$2")
jq -c '. + {pass: (.format_ok and .no_edits and .verdict=="PASS" and .false_positives==0)}' <<<"$out"
