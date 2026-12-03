#!/usr/bin/env bash
# providers/oc-glm.quota.sh: one JSON line with the Z.ai coding-plan quota windows.
# Reads the key from ZAI_KEY_FILE (default ~/.config/zai/api_key) into a request header through
# process substitution; the key is never printed, logged or put on a command line.
# Endpoint is undocumented (used by Z.ai's own usage tools); treat a failure as "unknown".
set -uo pipefail
kf=${ZAI_KEY_FILE:-$HOME/.config/zai/api_key}
[[ -r $kf ]] || { echo '{"quota":"unknown","reason":"no key file"}'; exit 0; }
curl -sS --max-time 20 -H @<(printf 'Authorization: Bearer %s\n' "$(tr -d '\n' <"$kf")") \
  "https://api.z.ai/api/monitor/usage/quota/limit" 2>/dev/null \
| jq -c '{level:.data.level, windows:[.data.limits[] | {type, unit, number, usage, used:.currentValue,
          remaining, pct:.percentage, reset:((.nextResetTime/1000)|floor|todate)}]}' 2>/dev/null \
  || echo '{"quota":"unknown","reason":"request failed"}'
