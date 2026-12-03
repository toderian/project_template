#!/usr/bin/env bash
# setup.sh <workdir>: repo with files/base committed, then files/head committed; CHANGE.diff untracked.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1; empty_repo "$wd"
cp -r "$here/files/base/." "$wd/"; git -C "$wd" add -A; git -C "$wd" commit -q -m "chore: base"
git -C "$wd" rev-parse HEAD > "$(dirname "$wd")/base.rev"
cp -r "$here/files/head/." "$wd/"; git -C "$wd" add -A; git -C "$wd" commit -q -m "feat: artifact helpers"
git -C "$wd" diff "$(cat "$(dirname "$wd")/base.rev")" HEAD > "$wd/CHANGE.diff"
git -C "$wd" rev-parse HEAD > "$(dirname "$wd")/head.rev"
