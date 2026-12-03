#!/usr/bin/env bash
# providers/oc-glm.sh <workdir> <prompt_file>
# OpenCode headless through an `oc-glm`-style wrapper (OpenCode with a GLM provider config).
# Env: BENCH_OUT (dir for raw.jsonl, stderr.log, final.txt; default <workdir>/..),
#      BENCH_TIMEOUT (s, default 900), MODEL or BENCH_MODEL (provider/model, e.g.
#      zai-coding-plan/glm-5.4; default: the wrapper config's model), EFFORT (passed as
#      `--variant`, provider-specific reasoning effort such as minimal|high|max; optional),
#      BENCH_READONLY=1 (deny edit/bash/web via OPENCODE_PERMISSION), OC_BIN (default oc-glm),
#      BENCH_NO_NOTE=1 (do not append the sandbox note below).
# Headless `run` auto-rejects any tool call the config marks `ask` (here: rm, sudo, ssh, scp, rsync,
# and file tools outside the start dir). The model then usually ends the session with exit 0 and
# no reply, so the note tells it up front, and `permission_rejections` counts the rejections.
# Prints one JSON line: exit, wall_s, tokens_*, peak_context, steps, session, errors, final_text_path.
set -uo pipefail
wd=$(cd "$1" && pwd); pf=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
out=${BENCH_OUT:-$(dirname "$wd")}; mkdir -p "$out"
args=(run --format json --dir "$wd" --title "bench-$(basename "$out")")
model=${MODEL:-${BENCH_MODEL:-}}
[[ -n $model ]] && args+=(-m "$model")
[[ -n ${EFFORT:-} ]] && args+=(--variant "$EFFORT")
if [[ ${BENCH_READONLY:-0} == 1 ]]; then
  export OPENCODE_PERMISSION='{"edit":"deny","bash":"deny","webfetch":"deny","websearch":"deny"}'
  export OPENCODE_DISABLE_PROJECT_CONFIG=1
fi
prompt=$pf
if [[ ${BENCH_NO_NOTE:-0} != 1 && ${BENCH_READONLY:-0} != 1 ]]; then
  prompt=$out/prompt.oc.md
  { cat "$pf"; printf '\n\n%s\n' "Sandbox note: shell commands containing rm, sudo, ssh, scp or rsync, and file edits outside this directory, are rejected without asking and end your run. Do not use them; make scratch dirs with mktemp -d and leave them."; } >"$prompt"
fi
start=$(date +%s.%N)
(cd "$wd" && timeout "${BENCH_TIMEOUT:-900}" "${OC_BIN:-oc-glm}" "${args[@]}" <"$prompt" >"$out/raw.jsonl" 2>"$out/stderr.log")
rc=$?
wall=$(echo "$(date +%s.%N) - $start" | awk '{printf "%.1f", $1 - $3}')
# Final text: text parts after the last tool call (the closing reply); all text if no tool call.
jq -rs '(to_entries | map(select(.value.type=="tool_use")) | last.key // -1) as $k
        | [to_entries[] | select(.key > $k and .value.type=="text") | .value.part.text] | join("\n")' \
  "$out/raw.jsonl" > "$out/final.txt" 2>/dev/null || : > "$out/final.txt"
# Timeout or a run that ended on a tool call: fall back to all text so the check still sees the diagnosis.
[[ -s $out/final.txt ]] || jq -r 'select(.type=="text") | .part.text' "$out/raw.jsonl" > "$out/final.txt" 2>/dev/null
rej=$(grep -c 'auto-rejecting' "$out/stderr.log" 2>/dev/null); rej=${rej:-0}
jq -sc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" --argjson rej "$rej" --arg model "${model:-default}" --arg effort "${EFFORT:-default}" '
  [.[] | select(.type=="step_finish") | .part.tokens] as $t
  | {exit:$rc, wall_s:($wall|tonumber),
     tokens_in:([$t[].input]|add // 0), tokens_out:([$t[].output]|add // 0),
     tokens_reasoning:([$t[].reasoning]|add // 0), tokens_cached:([$t[].cache.read]|add // 0),
     peak_context:([$t[].total]|max // 0), steps:($t|length),
     tool_calls:([.[]|select(.type=="tool_use")]|length),
     tool_errors:([.[]|select(.type=="tool_use" and .part.state.status=="error")]|length),
     errors:([.[]|select(.type=="error")|(.error.data.message // .error.name // tostring)]),
     permission_rejections:$rej, model:$model, effort:$effort,
     session:(map(.sessionID // empty)|first),
     final_text_path:$f}' "$out/raw.jsonl" 2>/dev/null \
  || jq -nc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" \
       '{exit:$rc, wall_s:($wall|tonumber), tokens_in:null, tokens_out:null, tokens_cached:null, final_text_path:$f}'
