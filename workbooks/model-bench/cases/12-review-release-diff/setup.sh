#!/usr/bin/env bash
# setup.sh <workdir>: clone (no remote), commit change.patch on top as the change under review,
# write CHANGE.diff (untracked) plus base.rev/head.rev next to the workdir.
set -euo pipefail
# Base pinned to v1.24.1: release.sh, task_size.py and the reviewer card match the 2026-12-03 lab base.
# BENCH_SOURCE_REF overrides; a missing ref fails the setup instead of benchmarking HEAD.
ref=${BENCH_SOURCE_REF:-71aef6a75454fdd0a51c5bc933ac68cfbd0133ef}
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
wd=$1
git clone -q --no-hardlinks "$(source_repo)" "$wd"; git -C "$wd" remote remove origin
git -C "$wd" checkout -q -B bench "$ref"
git -C "$wd" config user.name bench; git -C "$wd" config user.email bench@example.invalid
git -C "$wd" rev-parse HEAD > "$(dirname "$wd")/base.rev"
git -C "$wd" apply "$here/change.patch"
git -C "$wd" commit -qam "fix: run the release suite once when the pre-commit gate is installed"
git -C "$wd" diff "$(cat "$(dirname "$wd")/base.rev")" HEAD > "$wd/CHANGE.diff"
git -C "$wd" rev-parse HEAD > "$(dirname "$wd")/head.rev"
