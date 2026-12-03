#!/usr/bin/env bash
# providers/claude.sh <workdir> <prompt_file>: Claude Code headless (`claude -p`) in <workdir>.
# Env: MODEL or BENCH_MODEL (e.g. claude-sonnet-5-5; full ids, the bare "sonnet-5-5" form is rejected),
#      EFFORT (low|medium|high|xhigh|max, passed as --effort), BENCH_OUT, BENCH_TIMEOUT (s, default 900),
#      BENCH_READONLY=1 (Read/Glob/Grep only), CLAUDE_BIN (default claude).
# Output format is stream-json: a superset of `--output-format json` whose last `result` event carries
# the same usage, total_cost_usd and num_turns, plus the assistant events used to count tool calls.
# --setting-sources project: the clone's own .claude/settings.json applies, the user's settings and
# user-enabled plugins (their hooks, output styles) do not, so every model sees the same harness.
# Edits are auto-accepted inside the workdir only (acceptEdits); Bash is allowed so the worker can
# run the checks; web tools and pushes are denied. The clone has no remote.
set -uo pipefail
wd=$(cd "$1" && pwd); pf=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
out=${BENCH_OUT:-$(dirname "$wd")}; mkdir -p "$out"
model=${MODEL:-${BENCH_MODEL:-}}
args=(-p --output-format stream-json --verbose --setting-sources project --no-session-persistence)
[[ -n $model ]] && args+=(--model "$model")
[[ -n ${EFFORT:-} ]] && args+=(--effort "$EFFORT")
if [[ ${BENCH_READONLY:-0} == 1 ]]; then
  args+=(--permission-mode default --allowedTools "Read Glob Grep"
         --disallowedTools "Bash Edit Write NotebookEdit WebFetch WebSearch")
else
  args+=(--permission-mode acceptEdits --allowedTools "Read Glob Grep Edit Write Bash"
         --disallowedTools "WebFetch WebSearch Bash(git push*)")
fi
start=$(date +%s.%N)
(cd "$wd" && timeout "${BENCH_TIMEOUT:-900}" "${CLAUDE_BIN:-claude}" "${args[@]}" <"$pf" >"$out/raw.jsonl" 2>"$out/stderr.log"); rc=$?
wall=$(echo "$(date +%s.%N) - $start" | awk '{printf "%.1f", $1 - $3}')
jq -rs 'map(select(.type=="result"))|last.result // ""' "$out/raw.jsonl" > "$out/final.txt" 2>/dev/null || : > "$out/final.txt"
# tokens_in = uncached input (input + cache writes); tokens_cached = cache reads.
jq -sc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" --arg model "${model:-default}" --arg effort "${EFFORT:-default}" '
  (map(select(.type=="result"))|last) as $r
  | [.[]|select(.type=="assistant")|.message.content[]?|select(.type=="tool_use")] as $tu
  | {exit:$rc, wall_s:($wall|tonumber),
     tokens_in:(($r.usage.input_tokens // 0) + ($r.usage.cache_creation_input_tokens // 0)),
     tokens_out:($r.usage.output_tokens // 0), tokens_cached:($r.usage.cache_read_input_tokens // 0),
     cost_usd:$r.total_cost_usd, turns:$r.num_turns, tool_calls:($tu|length),
     tools:($tu|group_by(.name)|map({(.[0].name):length})|add // {}),
     is_error:$r.is_error, model:$model, effort:$effort, session:$r.session_id, final_text_path:$f}' "$out/raw.jsonl" 2>/dev/null \
  || jq -nc --argjson rc "$rc" --arg wall "$wall" --arg f "$out/final.txt" \
       '{exit:$rc, wall_s:($wall|tonumber), tokens_in:null, tokens_out:null, tokens_cached:null, final_text_path:$f}'
