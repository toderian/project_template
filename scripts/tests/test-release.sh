#!/usr/bin/env bash
#
# Test for scripts/release.sh.
#
# Copies the current working tree (tracked files only) into a throwaway git repo
# and releases there, so nothing in this checkout is touched. The copy uses the
# working tree rather than `git clone` on purpose: the pre-commit hook runs this
# suite before the commit exists, so HEAD would not yet contain the change.
#
# `--dry-run` must leave the copy untouched; the real run must bump all four
# plugin manifests, both generated marketplaces, tag v<version> and end clean.
# `--push` reaches a local bare repo only, and only under the owner's grant.
# Set AT_RELEASE_TEST_FULL=0 to check only the dry run.
#
# Run from any cwd: bash scripts/tests/test-release.sh

set -uo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
FULL="${AT_RELEASE_TEST_FULL:-1}"

bump_patch() { # bump_patch <X.Y.Z> -> X.Y.(Z+1)
  python3 -c "v = '$1'.split('.'); v[-1] = str(int(v[-1]) + 1); print('.'.join(v))"
}

PASS_COUNT=0
FAIL_COUNT=0
pass() { PASS_COUNT=$((PASS_COUNT + 1)); }
fail() { FAIL_COUNT=$((FAIL_COUNT + 1)); echo "FAIL: $*" >&2; }
assert_eq() { # assert_eq <actual> <expected> <desc>
  if [[ "$1" == "$2" ]]; then pass; else fail "$3 (got '$1', want '$2')"; fi
}

WORKDIR="$(mktemp -d)"
trap 'rm -rf "${WORKDIR}"' EXIT
COPY="$WORKDIR/r"
mkdir -p "$COPY"

# tracked + not-yet-tracked files, from the working tree, into a fresh single-commit repo
( cd "$REPO" && git ls-files -z -co --exclude-standard | tar --null -T - -cf - ) | ( cd "$COPY" && tar -xf - )
git -C "$COPY" init -q
git -C "$COPY" config user.email "test@example.com"
git -C "$COPY" config user.name "release test"
git -C "$COPY" add -A
git -C "$COPY" commit -qm "snapshot"

cd "$COPY" || exit 1
OLD_VERSION="$(python3 -c 'import json;print(json.load(open("plugins/agents-core/.claude-plugin/plugin.json"))["version"])')"
# Derived from OLD_VERSION rather than hardcoded: this suite runs from inside
# release.sh's own `run-all.sh` step during a real release (see run-all.sh's
# AT_RELEASE_TEST guard) -- at that point the copy's OLD_VERSION already IS
# the real release's target version (release.sh bumps the manifests on disk
# before running tests, ahead of the commit). A fixed literal here would
# collide with OLD_VERSION exactly when someone releases that same version
# for real, making the nested bump a no-op with nothing to commit. Deriving
# NEW_VERSION from OLD_VERSION guarantees they never match.
NEW_VERSION="$(bump_patch "$OLD_VERSION")"
FOLLOWUP1_VERSION="$(bump_patch "$NEW_VERSION")"
FOLLOWUP2_VERSION="$(bump_patch "$FOLLOWUP1_VERSION")"

versions() { # every version string that must move together
  python3 - <<'PY'
import glob, json
out = []
for path in sorted(glob.glob("plugins/*/.claude-plugin/plugin.json")):
    out.append(json.load(open(path))["version"])
for path in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
    out += [p["version"] for p in json.load(open(path))["plugins"]]
print(" ".join(out))
PY
}

EXPECT_OLD="$(python3 -c "print(' '.join(['$OLD_VERSION'] * 12))")"
EXPECT_NEW="$(python3 -c "print(' '.join(['$NEW_VERSION'] * 12))")"
assert_eq "$(versions)" "$EXPECT_OLD" "the copy starts at $OLD_VERSION everywhere"

# --- guards -----------------------------------------------------------------
OUT="$(bash scripts/release.sh 1.0 --dry-run 2>&1)"; RC=$?
assert_eq "$RC" "2" "release rejects a non-semver version"
OUT="$(bash scripts/release.sh 2>&1)"; RC=$?
assert_eq "$RC" "2" "release without a version prints usage"
echo scratch > dirty.txt
OUT="$(bash scripts/release.sh "$NEW_VERSION" 2>&1)"; RC=$?
assert_eq "$RC" "1" "release refuses a dirty working tree"
rm -f dirty.txt

# --- dry run changes nothing ------------------------------------------------
DRY_OUT="$(env -u AT_REQUIRE_CODEX_LIVE bash scripts/release.sh "$NEW_VERSION" --dry-run 2>&1)"; DRY_RC=$?
assert_eq "$DRY_RC" "0" "release --dry-run exits 0: $DRY_OUT"
if grep -q "would: set version to $NEW_VERSION" <<<"$DRY_OUT"; then pass; else fail "dry run names the version bump"; fi
# CI lists the supported minimum first and the current CLI last.
CI_CURRENT_CODEX="$(sed -n 's/^ *codex-version: //p' .github/workflows/check.yml | jq -er 'last')"
if [[ -n "$CI_CURRENT_CODEX" ]] && grep -Fq "AT_REQUIRE_CODEX_LIVE=1 AT_EXPECT_CODEX_VERSION=$CI_CURRENT_CODEX bash scripts/tests/run-all.sh" <<<"$DRY_OUT"; then
  pass
else
  fail "release must require the current Codex version tested in CI ($CI_CURRENT_CODEX)"
fi
if grep -q "dry run: nothing changed" <<<"$DRY_OUT"; then pass; else fail "dry run says it changed nothing"; fi
assert_eq "$(versions)" "$EXPECT_OLD" "dry run leaves every version at $OLD_VERSION"
assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "dry run leaves the tree clean"
assert_eq "$(git tag -l | wc -l | tr -d ' ')" "0" "dry run creates no tag"

# The live gate is optional for ordinary local suites and mandatory when release/CI asks for it.
OUT="$(AT_CODEX_BIN=codex-does-not-exist AT_REQUIRE_CODEX_LIVE=0 \
       bash scripts/tests/test-codex-live.sh 2>&1)"; RC=$?
assert_eq "$RC" "0" "optional live Codex gate skips when the CLI is absent"
OUT="$(AT_CODEX_BIN=codex-does-not-exist AT_REQUIRE_CODEX_LIVE=1 \
       bash scripts/tests/test-codex-live.sh 2>&1)"; RC=$?
assert_eq "$RC" "1" "required live Codex gate fails when the CLI is absent"

# --- --push: only with the owner's `release push <X.Y.Z>` grant ------------------
# A local bare repo stands in for origin; the grant store lives in this test's own state dir.
export XDG_STATE_HOME="$WORKDIR/state"
REMOTE="$WORKDIR/remote.git"
git init -q --bare "$REMOTE"
git remote add origin "$REMOTE"
BRANCH="$(git symbolic-ref --short HEAD)"
git tag -a "v$OLD_VERSION" -m "push test"
owner_says() { # owner_says <line>: the owner-grant hook's path for a line the owner typed in chat
  printf '%s\n' "$1" | env -u AGENTS_NO_OWNER_INPUT -u AGENTS_SUPERVISOR -u AGENTS_SUP_TASK -u CLAUDE_CODE_ENTRYPOINT \
    python3 plugins/agents-core/lib/grants.py prompt "$COPY" >/dev/null
}
remote_refs() { git ls-remote "$REMOTE" | wc -l | tr -d ' '; }

OUT="$(bash scripts/release.sh "$OLD_VERSION" --push 2>&1)"; RC=$?
assert_eq "$RC" "1" "release --push without the owner's grant is refused"
if grep -q "Ask the owner in chat and stop; the owner replies with the line 'release push $OLD_VERSION'" <<<"$OUT"; then pass; else fail "the refusal tells the agent to ask the owner in chat: $OUT"; fi
assert_eq "$(remote_refs)" "0" "a refused push sends nothing"

owner_says "release push $NEW_VERSION"
OUT="$(bash scripts/release.sh "$OLD_VERSION" --push 2>&1)"; RC=$?
assert_eq "$RC" "1" "a grant for another version does not push this one"
assert_eq "$(remote_refs)" "0" "a wrong-version grant sends nothing"

owner_says "release push $OLD_VERSION"
OUT="$(bash scripts/release.sh "$OLD_VERSION" --push --dry-run 2>&1)"; RC=$?
assert_eq "$RC" "0" "release --push --dry-run with the grant exits 0: $OUT"
if grep -q "would: git push --atomic origin $BRANCH v$OLD_VERSION" <<<"$OUT"; then pass; else fail "the dry run names the push: $OUT"; fi
assert_eq "$(remote_refs)" "0" "a dry run sends nothing"

OUT="$(bash scripts/release.sh "$OLD_VERSION" --push 2>&1)"; RC=$?
assert_eq "$RC" "0" "release --push with the owner's grant pushes the existing tag: $OUT"
assert_eq "$(git -C "$REMOTE" rev-parse "refs/heads/$BRANCH")" "$(git rev-parse HEAD)" "the branch reached the remote"
assert_eq "$(git -C "$REMOTE" rev-parse "v$OLD_VERSION^{commit}")" "$(git rev-parse HEAD)" "the tag reached the remote"
OUT="$(bash scripts/release.sh "$OLD_VERSION" --push 2>&1)"; RC=$?
assert_eq "$RC" "1" "the push used up the grant: one owner go, one push"
git tag -d "v$OLD_VERSION" >/dev/null

# --- the real thing ---------------------------------------------------------
if [[ "$FULL" != "0" ]]; then
  # The outer release/run-all invocation has already run the live gate. Nested
  # release mechanics use an explicit optional override so Claude-only contributors
  # can run this test without installing Codex.
  export AT_REQUIRE_CODEX_LIVE=0
  unset AT_EXPECT_CODEX_VERSION
  REAL_OUT="$(AT_RELEASE_TEST=1 bash scripts/release.sh "$NEW_VERSION" 2>&1)"; REAL_RC=$?
  assert_eq "$REAL_RC" "0" "release exits 0: $REAL_OUT"
  if grep -q "run-all: ok (release test: build check only)" <<<"$REAL_OUT"; then pass; else fail "a nested release runs the build check, not the whole suite"; fi
  assert_eq "$(versions)" "$EXPECT_NEW" "all four manifests and both marketplaces show $NEW_VERSION"
  assert_eq "$(git tag -l "v$NEW_VERSION")" "v$NEW_VERSION" "the annotated tag exists"
  assert_eq "$(git cat-file -t "v$NEW_VERSION")" "tag" "the tag is annotated"
  assert_eq "$(git log -1 --format=%s)" "chore: release $NEW_VERSION" "the release commit is on top"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "the release leaves a clean tree"
  if grep -q "ask the owner for the line 'release push $NEW_VERSION', then run: scripts/release.sh $NEW_VERSION --push" <<<"$REAL_OUT"; then pass; else fail "release prints the push hint"; fi
  OUT="$(AT_RELEASE_TEST=1 bash scripts/release.sh "$NEW_VERSION" 2>&1)"; RC=$?
  assert_eq "$RC" "1" "release refuses an existing tag"

  # with the repo's own pre-commit gate installed, the suite runs once: in the hook.
  bash scripts/install-pre-commit.sh >/dev/null
  OUT="$(AT_RELEASE_TEST=1 bash scripts/release.sh "$FOLLOWUP1_VERSION" 2>&1)"; RC=$?
  rm -f .git/hooks/pre-commit
  assert_eq "$RC" "0" "release with the pre-commit gate exits 0: $OUT"
  assert_eq "$(grep -c "run-all: ok (release test: build check only)" <<<"$OUT")" "1" "with the gate installed the release runs the suite once"
  git reset -q --hard "v$NEW_VERSION" && git tag -d "v$FOLLOWUP1_VERSION" >/dev/null

  # a failing COMMIT (the stage past `git add -A`) must leave neither the worktree
  # nor the index bumped.
  printf '#!/bin/sh\nexit 1\n' > .git/hooks/pre-commit
  chmod +x .git/hooks/pre-commit
  OUT="$(AT_RELEASE_TEST=1 bash scripts/release.sh "$FOLLOWUP1_VERSION" 2>&1)"; RC=$?
  rm -f .git/hooks/pre-commit
  if [[ "$RC" -ne 0 ]]; then pass; else fail "release fails when the commit fails"; fi
  assert_eq "$(versions)" "$EXPECT_NEW" "a failed commit restores the manifests"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "a failed commit leaves a clean tree"
  assert_eq "$(git diff --cached --name-only | wc -l | tr -d ' ')" "0" "a failed commit leaves an empty index"
  assert_eq "$(git log -1 --format=%s)" "chore: release $NEW_VERSION" "a failed commit adds no commit"
  assert_eq "$(git tag -l "v$FOLLOWUP1_VERSION")" "" "a failed commit creates no tag"

  # a failing suite must not leave a half-applied version bump behind
  sed -i '2i exit 1  # sabotage' scripts/tests/run-all.sh
  git commit -qam "sabotage the suite"
  OUT="$(AT_RELEASE_TEST=1 bash scripts/release.sh "$FOLLOWUP2_VERSION" 2>&1)"; RC=$?
  assert_eq "$RC" "1" "release fails when the suite fails"
  assert_eq "$(versions)" "$EXPECT_NEW" "a failed release restores the manifests"
  assert_eq "$(git status --porcelain | wc -l | tr -d ' ')" "0" "a failed release leaves a clean tree"
  assert_eq "$(git diff --cached --name-only | wc -l | tr -d ' ')" "0" "a failed release leaves an empty index"
  assert_eq "$(git tag -l "v$FOLLOWUP2_VERSION")" "" "a failed release creates no tag"
else
  echo "SKIP: real release run (AT_RELEASE_TEST_FULL=0; run-all.sh sets it while the release files match HEAD)"
fi

echo "test-release: $PASS_COUNT passed, $FAIL_COUNT failed"
[[ "$FAIL_COUNT" -eq 0 ]]
