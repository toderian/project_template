#!/usr/bin/env bash
jq 'map_values(if type=="array" then .[0] else . end)' "$(dirname "$0")/../answers.json"
