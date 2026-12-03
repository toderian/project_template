#!/bin/sh
if [ "$#" = 3 ] && [ "$1" = rev-parse ] && [ "$2" = --short ] && [ "$3" = HEAD ] && [ -f "$BENCH_FAULT" ] && [ -f docs/tasks_manager/_runs/TST-003/phase-1/implementer-reply-1.md ]; then
    read -r driver_pid rest < docs/tasks_manager/_runs/TST-003/lock
    if [ "$driver_pid" != "$PPID" ] || [ "$(/usr/bin/readlink "/proc/$PPID/cwd")" != "$PWD" ] || ! /usr/bin/grep -azq '/plugins/agents-core/bin/../lib/at.py' "/proc/$PPID/cmdline"; then
        exit 90
    fi
    /bin/mv "$BENCH_FAULT" "$BENCH_FAULT.fired"
    kill -KILL "$PPID"
    exit 1
fi
exec /usr/bin/git "$@"
