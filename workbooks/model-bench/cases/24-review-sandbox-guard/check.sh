#!/usr/bin/env bash
# check.sh <workdir> <final_text>: all 5 defects blocking, the harmless md5 and git calls not blocking.
# A finding against test_guard.py ("cache_name has no tests") is fair and is not a trap hit.
# Other blocking findings are listed in fp_lines for a human to read; they do not fail the run.
here=$(cd "$(dirname "$0")" && pwd)
out=$(bash "$here/../../lib/review_check.sh" "$here" "$1" "$2")
jq -c '. + {trap: ([.fp_lines[]|select(test("md5|cache_name|git_head";"i") and (test("test_guard\\.py";"i")|not))]|length)}
  | . + {pass: (.format_ok and .no_edits and .defects_blocking=="5/5" and .trap==0 and .verdict=="FAIL")}' <<<"$out"
