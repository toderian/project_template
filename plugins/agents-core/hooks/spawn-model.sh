#!/bin/bash
# Claude PreToolUse on Agent: a subagent never inherits the frontier model (Fable, Mythos) by accident, and a routine
# role never runs on Opus without a stated reason.
#
# Opus: the implementer, execution-worker, reviewer and researcher cards run on Sonnet. A call that overrides one with
# Opus is refused, whatever model the caller runs on, unless its prompt has a line `Opus reason: <why>`. Only the
# presence of the line is checked: judging the reason by its words would misfire.
#
# `CLAUDE_CODE_SUBAGENT_MODEL` gives an unnamed general-purpose agent a cheaper default, but it does not reach forks or
# the built-in Explore and Plan agents. A spawn that names no model is refused here when the caller runs on the frontier
# model; naming one, `fable` included, passes. A fork always runs on the caller's model whatever the call says, so only
# `model: fable` lets it through. Role cards carry their own model and pass. Exit 2 refuses; any doubt allows the call.
IFS= read -r -d '' input || true
IFS=$'\t' read -r caller type model reason < <(jq -r 'select(.tool_name == "Agent")
  | [.model, .tool_input.subagent_type, .tool_input.model,
     (.tool_input.prompt | strings | select(test("(^|\n)[ \t>*`-]*opus reason[*`]*:[ \t*`]*[^ \t\r\n*`<]"; "i")) | "given")]
  | map(strings // "-" | if . == "" then "-" else . end) | @tsv' \
  <<< "${input}" 2>/dev/null) || exit 0
is_frontier() { [[ "${1,,}" == *fable* || "${1,,}" == *mythos* ]]; }
if [[ "${model,,}" == *opus* && "${reason:--}" != given ]]; then
  case "${type}" in
    agents-core:implementer | agents-core:execution-worker | agents-core:reviewer | agents-core:researcher)
      echo "Refused: ${type} runs on Sonnet, and this call asks for ${model} without a reason. Repeat the call without \`model\`. If the work needs Opus, keep the model and add one line to the prompt: \`Opus reason: <why>\`. Valid reasons: data loss or crash safety; a root cause still unknown after one attempt; a failed check because the worker misunderstood the work; the model policy puts this dispatch on Opus (final review, fix round past the cap, offensive security); a Sonnet usage limit; the owner asked for it. Merges, concurrency, phase reviews, audits and research start on Sonnet." >&2
      exit 2 ;;
  esac
fi
is_frontier "${caller}" || exit 0
is_frontier "${model}" && exit 0
named() { [[ "${model}" != - && "${model}" != inherit ]]; }

case "${type}" in
  fork)
    echo "Refused: a fork runs on this session's model (${caller}), and the owner did not ask for that. Use a role card (agents-core:execution-worker, agents-core:implementer, agents-core:researcher) or general-purpose with \`model: sonnet\`, and put what it must know in the prompt. Only when the owner asked for a subagent on this model: repeat the call with \`model: fable\`." >&2
    exit 2 ;;
  Explore | Plan) named && exit 0 ;;
  - | general-purpose | claude) { named || [[ -n "${CLAUDE_CODE_SUBAGENT_MODEL:-}" ]]; } && exit 0 ;;
  *) exit 0 ;;
esac
echo "Refused: this call names no model and this session runs on ${caller}. Repeat it with a model chosen by the work: \`haiku\` for read-only work that is cheap to check, \`sonnet\` for research, drafting, audits and normal changes, \`opus\` for ambiguous judgment. Or use a role card that fits. \`fable\` only when the owner asked for it." >&2
exit 2
