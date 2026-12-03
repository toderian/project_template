#!/usr/bin/env bash
# setup.sh <workdir>: a fresh `git clone --no-hardlinks` of the source repo with its remote removed,
# so nothing can be pushed back. Writes base.rev next to the workdir.
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"
git clone -q --no-hardlinks "$(source_repo)" "$1"
git -C "$1" remote remove origin
git -C "$1" checkout -q --detach "${BENCH_SOURCE_REF:-HEAD}" 2>/dev/null || true
git -C "$1" checkout -q -B bench
git -C "$1" config user.name bench; git -C "$1" config user.email bench@example.invalid
git -C "$1" rev-parse HEAD > "$(dirname "$1")/base.rev"
