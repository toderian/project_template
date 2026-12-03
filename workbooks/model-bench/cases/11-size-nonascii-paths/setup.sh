#!/usr/bin/env bash
# setup.sh <workdir>: a fresh `git clone --no-hardlinks` of the source repo with its remote removed,
# so nothing can be pushed back. Writes base.rev next to the workdir.
set -euo pipefail
# Base pinned to v1.24.1: release.sh, task_size.py and the reviewer card match the 2026-12-03 lab base.
# BENCH_SOURCE_REF overrides; a missing ref fails the setup instead of benchmarking HEAD.
ref=${BENCH_SOURCE_REF:-71aef6a75454fdd0a51c5bc933ac68cfbd0133ef}
source "$(dirname "$0")/../../lib/common.sh"
git clone -q --no-hardlinks "$(source_repo)" "$1"
git -C "$1" remote remove origin
git -C "$1" checkout -q --detach "$ref"
git -C "$1" checkout -q -B bench
git -C "$1" config user.name bench; git -C "$1" config user.email bench@example.invalid
git -C "$1" rev-parse HEAD > "$(dirname "$1")/base.rev"
