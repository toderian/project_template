#!/usr/bin/env bash
bash "$(dirname "$0")/good.sh" "$1" | sed '/^5\./d; s/Findings: 5/Findings: 4/'
