#!/usr/bin/env bash
# Syncs and replaces atomically, but a crash between snapshot and log truncation counts increments twice.
bash "$(dirname "$0")/good.sh" "$1" && sed -i 's/if n > self.seq:/if True:/' "$1/kv.py"
