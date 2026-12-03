#!/usr/bin/env bash
# providers/noop.sh <workdir> <prompt_file>: does nothing. Use it to check that a case's setup and
# check scripts work and that an untouched workdir fails the check.
out=${BENCH_OUT:-$(dirname "$1")}; : > "$out/final.txt"
jq -nc --arg f "$out/final.txt" '{exit:0, wall_s:0, tokens_in:0, tokens_out:0, tokens_cached:0, final_text_path:$f}'
