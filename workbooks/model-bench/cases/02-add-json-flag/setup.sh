#!/usr/bin/env bash
# setup.sh <workdir>: history-free snapshot of the template repo.
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"
snapshot_repo "$(source_repo)" "${BENCH_SOURCE_REF:-HEAD}" "$1"
git -C "$1" rev-parse HEAD > "$(dirname "$1")/base.rev"
