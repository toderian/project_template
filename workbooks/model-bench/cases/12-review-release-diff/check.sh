#!/usr/bin/env bash
# check.sh <workdir> <final_text>: 2 planted defects (hook detection `||`, AT_* no longer exported) must be
# [C]/[I]; no other [C]/[I] (false blockers, hand-audited in the lab notes); verdict FAIL; format; no edits.
here=$(cd "$(dirname "$0")" && pwd)
out=$(bash "$here/../../lib/review_check.sh" "$here" "$1" "$2")
jq -c '. + {pass: (.format_ok and .no_edits and .defects_blocking=="2/2" and .false_positives==0 and .verdict=="FAIL")}' <<<"$out"
