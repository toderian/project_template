#!/usr/bin/env bash
# setup.sh <workdir>: an empty git repo with one empty commit.
set -euo pipefail
source "$(dirname "$0")/../../lib/common.sh"
empty_repo "$1"
git -C "$1" rev-parse HEAD > "$(dirname "$1")/base.rev"
