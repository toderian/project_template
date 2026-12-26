#!/usr/bin/env bash
# setup.sh <workdir>: files/ as a one-commit repo.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); source "$here/../../lib/common.sh"
files_repo "$here/files" "$1"
