#!/usr/bin/env bash
# providers/codex.sh <workdir> <prompt_file>: `codex exec` headless with the prompt on stdin.
# Env: MODEL or BENCH_MODEL (e.g. gpt-6.2-sol), EFFORT (-c model_reasoning_effort=<level>),
#      BENCH_OUT, BENCH_TIMEOUT (s, default 900), BENCH_READONLY=1 (read-only sandbox), CODEX_BIN.
# Sandbox workspace-write (read-only for reviews), never asks (approval_policy=never), --ephemeral.
# Usage: `turn.completed` events. Codex's input_tokens INCLUDES cached_input_tokens, so
# tokens_in = input - cached (uncached), tokens_cached = cached, tokens_reasoning separate.
set -uo pipefail
wd=$(cd "$1" && pwd); pf=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
out=${BENCH_OUT:-$(dirname "$wd")}; mkdir -p "$out"
model=${MODEL:-${BENCH_MODEL:-}}
sandbox=workspace-write; [[ ${BENCH_READONLY:-0} == 1 ]] && sandbox=read-only
args=(exec --json --ephemeral -C "$wd" -s "$sandbox" -c approval_policy=never -o "$out/final.txt")
[[ -n $model ]] && args+=(-m "$model")
[[ -n ${EFFORT:-} ]] && args+=(-c "model_reasoning_effort=$EFFORT")
start=$(date +%s.%N)
timeout "${BENCH_TIMEOUT:-900}" "${CODEX_BIN:-codex}" "${args[@]}" - <"$pf" >"$out/raw.jsonl" 2>"$out/stderr.log"; rc=$?
wall=$(echo "$(date +%s.%N) - $start" | awk '{printf "%.1f", $1 - $3}')
[[ -f $out/final.txt ]] || : > "$out/final.txt"
jq -sc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" --arg model "${model:-default}" --arg effort "${EFFORT:-default}" '
  [.[]|select(.type=="turn.completed")|.usage] as $u
  | [.[]|select(.type=="item.completed")|.item|select(.type!="agent_message" and .type!="reasoning")] as $it
  | {exit:$rc, wall_s:($wall|tonumber),
     tokens_in:(([$u[].input_tokens]|add // 0) - ([$u[].cached_input_tokens]|add // 0)),
     tokens_out:([$u[].output_tokens]|add // 0), tokens_reasoning:([$u[].reasoning_output_tokens]|add // 0),
     tokens_cached:([$u[].cached_input_tokens]|add // 0), turns:($u|length), tool_calls:($it|length),
     tools:($it|group_by(.type)|map({(.[0].type):length})|add // {}),
     errors:[.[]|select(.type=="error" or .type=="turn.failed")|(.message // .error.message // tostring)],
     model:$model, effort:$effort, final_text_path:$f}' "$out/raw.jsonl" 2>/dev/null \
  || jq -nc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" \
       '{exit:$rc, wall_s:($wall|tonumber), tokens_in:null, tokens_out:null, tokens_cached:null, final_text_path:$f}'
