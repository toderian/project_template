#!/usr/bin/env bash
# Manual Linux x86_64 replay. No real service or authentication is used.
set -euo pipefail

[[ $# = 3 ]] || { echo "Usage: $0 exec|stdio|tui restricted|control|with-tui-mcp MODEL" >&2; exit 2; }
probe_dir=$(cd -- "$(dirname -- "$0")" && pwd)
cli_entry=$(readlink -f "$(command -v codex)")
package_dir=${CODEX_TEST_PACKAGE:-"$(dirname "$(dirname "$cli_entry")")/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl"}
python_bin=$(readlink -f /usr/bin/python3)
stdlib=$(/usr/bin/python3 -I -S -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')

exec timeout 30 "$package_dir/codex-resources/bwrap" \
    --unshare-all --die-with-parent --new-session --clearenv \
    --setenv PATH /usr/bin --setenv HOME /fake-home --setenv CODEX_HOME /fake-home/codex \
    --setenv FAKE_CODEX_KEY synthetic-only --setenv TERM dumb \
    --ro-bind "$python_bin" /usr/bin/python3 --ro-bind "$stdlib" "$stdlib" \
    --ro-bind /usr/lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu \
    --ro-bind /usr/lib64 /usr/lib64 --ro-bind /usr/share/terminfo /usr/share/terminfo \
    --ro-bind /usr/bin/false /usr/bin/false --ro-bind /usr/bin/dash /usr/bin/dash \
    --symlink dash /usr/bin/sh --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /workspace --tmpfs /fake-home \
    --ro-bind "$package_dir/bin/codex" /codex --ro-bind "$probe_dir/probe.py" /probe.py \
    --chdir /workspace -- /usr/bin/python3 -I -B -S /probe.py "$@"
