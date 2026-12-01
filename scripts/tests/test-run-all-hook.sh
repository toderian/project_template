#!/usr/bin/env bash
# Exercise the runner's startup under a real linked-worktree pre-commit hook.
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export GIT_CONFIG_GLOBAL="$tmp/gitconfig" GIT_CONFIG_NOSYSTEM=1
git init -q "$tmp/main"
git -C "$tmp/main" config user.name "hook test"
git -C "$tmp/main" config user.email "hook@example.com"
mkdir -p "$tmp/main/scripts/tests"
cp "$repo/scripts/tests/run-all.sh" "$tmp/main/scripts/tests/"
cp "$repo/scripts/install-pre-commit.sh" "$tmp/main/scripts/"
cat > "$tmp/main/scripts/build.py" <<'PY'
import os
import subprocess

fixture = os.environ["TEST_FIXTURE"]
subprocess.run(["git", "-C", fixture, "config", "--local", "test.owner", "fixture"], check=True)
PY
git -C "$tmp/main" add .
git -C "$tmp/main" commit -qm base
git -C "$tmp/main" worktree add -qb linked "$tmp/linked"
git init -q "$tmp/fixture"
bash "$tmp/linked/scripts/install-pre-commit.sh"
AT_RELEASE_TEST=1 TEST_FIXTURE="$tmp/fixture" git -C "$tmp/linked" commit --allow-empty -qm linked
[[ "$(git -C "$tmp/fixture" config --local --get test.owner)" == fixture ]]
[[ -z "$(git -C "$tmp/main" config --local --get test.owner)" ]]
echo "test-run-all-hook: ok"
