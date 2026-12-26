#!/usr/bin/env bash
# check.sh <workdir> <final_text>
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
hidden_check "$here" "$1" '^(ratelimit\.py|test_ratelimit\.py|\.gitignore)$'
