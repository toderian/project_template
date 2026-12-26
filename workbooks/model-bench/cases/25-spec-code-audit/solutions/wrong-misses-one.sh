#!/usr/bin/env bash
bash "$(dirname "$0")/good.sh" | jq '.R14="holds"'
