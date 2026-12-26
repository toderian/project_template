#!/usr/bin/env bash
bash "$(dirname "$0")/good.sh" | jq '.q7=7'
