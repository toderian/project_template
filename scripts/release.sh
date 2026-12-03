#!/usr/bin/env bash
#
# Cut a release of agents-template: one version for all four plugins.
#
#   scripts/release.sh <X.Y.Z> [--dry-run] [--push]
#
# Sets "version" in every plugins/*/.claude-plugin/plugin.json, regenerates the
# derived files (codex manifests, both marketplaces), runs the test suite, then
# commits and creates the annotated tag v<X.Y.Z>. Without --push it never pushes.
#
# --push: push the current branch and the tag to origin in one atomic push, only
# when the owner typed the line `release push <X.Y.Z>` in chat (recorded by the
# agents-core owner-grant hook; read with grants.py). The push ends that grant.
# With the tag already on HEAD, --push only pushes.

set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"

VERSION=""
DRY_RUN=0
PUSH=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --push) PUSH=1 ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "release: unknown option: $arg" >&2; exit 2 ;;
    *)
      if [[ -n "$VERSION" ]]; then echo "release: unexpected argument: $arg" >&2; exit 2; fi
      VERSION="$arg" ;;
  esac
done

if [[ -z "$VERSION" ]]; then
  echo "usage: scripts/release.sh <X.Y.Z> [--dry-run] [--push]" >&2
  exit 2
fi
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "release: '$VERSION' is not a semver X.Y.Z version" >&2
  exit 2
fi

TAG="v$VERSION"
MANIFESTS=(plugins/*/.claude-plugin/plugin.json)
say() { if [[ "$DRY_RUN" == 1 ]]; then echo "would: $*"; else echo "==> $*"; fi }

# grant_call <function>: run grants.<function>(repo, version) from this checkout's agents-core lib;
# exit 1 when it returns False.
grant_call() {
  python3 -I - "$REPO" "$VERSION" "$1" <<'PY'
import sys
repo, version, fn = sys.argv[1:4]
sys.path.insert(0, repo + "/plugins/agents-core/lib")
import grants
sys.exit(1 if getattr(grants, fn)(repo, version) is False else 0)
PY
}

# The push needs the owner's own go for this version, typed in chat. An agent never
# pushes a protected branch itself and never adds a push override.
if [[ "$PUSH" == 1 ]]; then
  if ! grant_call release_push; then
    echo "release: no owner go to push $VERSION. Ask the owner in chat and stop; the owner replies with the line 'release push $VERSION', then rerun this command." >&2
    exit 1
  fi
  BRANCH="$(git symbolic-ref --quiet --short HEAD)" || { echo "release: HEAD is detached; check out the release branch" >&2; exit 1; }
fi
push_release() {
  say "git push --atomic origin $BRANCH $TAG"
  if [[ "$DRY_RUN" == 0 ]]; then
    git push --atomic origin "refs/heads/$BRANCH:refs/heads/$BRANCH" "refs/tags/$TAG:refs/tags/$TAG" \
      || { echo "release: push failed; the release commit and $TAG stay local. Rerun: scripts/release.sh $VERSION --push" >&2; exit 1; }
    grant_call end_release || echo "release: pushed; the grant for $VERSION could not be removed" >&2
  fi
}

if [[ -n "$(git status --porcelain)" ]]; then
  echo "release: working tree is not clean; commit or stash first" >&2
  exit 1
fi
if git rev-parse -q --verify "refs/tags/$TAG" >/dev/null; then
  if [[ "$PUSH" == 1 && "$(git rev-parse "$TAG^{commit}")" == "$(git rev-parse HEAD)" ]]; then
    push_release
    if [[ "$DRY_RUN" == 1 ]]; then echo "dry run: nothing changed"; else echo "pushed $VERSION"; fi
    exit 0
  fi
  echo "release: tag $TAG already exists" >&2
  exit 1
fi

# Add-on pins are edited by hand; say so when one fell behind. Never blocks a release.
if [[ -z "${AT_RELEASE_TEST:-}" ]]; then
  bash scripts/check-addon-pins.sh || echo "release: an add-on pin is behind; review it before or after this release" >&2
fi

CURRENT="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' "${MANIFESTS[0]}")"
echo "release: $CURRENT -> $VERSION (${#MANIFESTS[@]} plugins)"

# Between the version bump and the commit, a failure — build, tests, or the commit
# itself, which `git add -A` has already staged by then — would leave the bumped
# state behind. The tree was verified clean above, so restoring index and worktree
# from HEAD discards only our own edits. No untracked leftovers are possible:
# scripts/build.py writes a fixed set of targets (both marketplaces, and per plugin
# the .codex-plugin manifest, hooks.codex.json and codex/agents/*.toml), all of
# them already tracked, and a release edits nothing but the version key.
ROLLBACK=0
rollback_on_failure() {
  local rc=$?
  if [[ "$rc" != 0 && "$ROLLBACK" == 1 ]]; then
    echo "release: failed; restoring version $CURRENT" >&2
    git restore --source=HEAD --staged --worktree . || true
  fi
  return "$rc"
}
trap rollback_on_failure EXIT

say "set version to $VERSION in ${MANIFESTS[*]}"
if [[ "$DRY_RUN" == 0 ]]; then
  ROLLBACK=1
  python3 - "$VERSION" "${MANIFESTS[@]}" <<'PY'
import json, sys
version, paths = sys.argv[1], sys.argv[2:]
for path in paths:
    with open(path) as fh:
        data = json.load(fh)          # dicts preserve insertion order
    data["version"] = version
    with open(path, "w") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
PY
fi

say "python3 scripts/build.py"
if [[ "$DRY_RUN" == 0 ]]; then python3 scripts/build.py; fi

REQUIRE_CODEX_LIVE=1
EXPECT_CODEX_VERSION=0.173.0
if [[ -n "${AT_RELEASE_TEST:-}" ]]; then
  REQUIRE_CODEX_LIVE="${AT_REQUIRE_CODEX_LIVE:-0}"
  EXPECT_CODEX_VERSION="${AT_EXPECT_CODEX_VERSION:-}"
fi
# AT_RELEASE_TEST_FULL=1: a release always runs the full release test, which an
# ordinary commit skips while the release files are unchanged (see run-all.sh).
# Git hooks inherit this environment, so when the pre-commit gate is installed the
# commit below runs the suite with these settings and the release runs it once,
# not twice. Without the gate the release runs it here, before the commit.
export AT_REQUIRE_CODEX_LIVE="$REQUIRE_CODEX_LIVE" AT_EXPECT_CODEX_VERSION="$EXPECT_CODEX_VERSION" AT_RELEASE_TEST_FULL=1
HOOK="$(git rev-parse --git-path hooks)/pre-commit"
if [[ -x "$HOOK" ]] && grep -q "scripts/tests/run-all.sh" "$HOOK"; then
  SUITE_WHERE="in the pre-commit hook"
else
  SUITE_WHERE="before the commit"
fi
say "AT_REQUIRE_CODEX_LIVE=$REQUIRE_CODEX_LIVE AT_EXPECT_CODEX_VERSION=${EXPECT_CODEX_VERSION:-none} bash scripts/tests/run-all.sh ($SUITE_WHERE)"
if [[ "$DRY_RUN" == 0 && "$SUITE_WHERE" == "before the commit" ]]; then
  bash scripts/tests/run-all.sh
fi

say "git commit -m 'chore: release $VERSION'"
if [[ "$DRY_RUN" == 0 ]]; then
  git add -A
  git commit -q -F - <<EOF
chore: release $VERSION

What changed: version $VERSION in all four plugin manifests, plus the generated
Codex manifests and both marketplace files.
Why: cut the $TAG release so downstream repos can pin and update to it.
Checks: python3 scripts/build.py; bash scripts/tests/run-all.sh.

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>
EOF
  ROLLBACK=0
fi

say "git tag -a $TAG -m 'agents-template $VERSION'"
if [[ "$DRY_RUN" == 0 ]]; then git tag -a "$TAG" -m "agents-template $VERSION"; fi

if [[ "$PUSH" == 1 ]]; then push_release; fi

if [[ "$DRY_RUN" == 1 ]]; then
  echo "dry run: nothing changed"
elif [[ "$PUSH" == 1 ]]; then
  echo "released and pushed $VERSION"
else
  echo "released $VERSION; to push, ask the owner for the line 'release push $VERSION', then run: scripts/release.sh $VERSION --push"
fi
