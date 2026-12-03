# Shared helpers for case setup/check scripts. Source, do not run.

# snapshot_repo <src-repo> <ref> <dest>: a history-free copy of <ref> as a fresh one-commit repo
# with no remote, so the model cannot read the original history or push anywhere.
snapshot_repo() {
  local src=$1 ref=$2 dest=$3
  mkdir -p "$dest"
  git -C "$src" archive "$ref" | tar -x -C "$dest"
  git -C "$dest" init -q
  git -C "$dest" config user.name bench
  git -C "$dest" config user.email bench@example.invalid
  git -C "$dest" add -A
  git -C "$dest" commit -q -m "chore: base snapshot"
}

# empty_repo <dest>
empty_repo() {
  mkdir -p "$1"
  git -C "$1" init -q
  git -C "$1" config user.name bench
  git -C "$1" config user.email bench@example.invalid
  git -C "$1" commit -q --allow-empty -m "chore: init"
}

# source_repo: the repo to snapshot for repo cases. BENCH_SOURCE_REPO overrides; else the repo
# that contains this workbook.
source_repo() {
  if [[ -n ${BENCH_SOURCE_REPO:-} ]]; then echo "$BENCH_SOURCE_REPO"; return; fi
  git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel 2>/dev/null \
    || { echo "set BENCH_SOURCE_REPO to a checkout of the template repo" >&2; return 1; }
}

# changed_files <repo> <base-rev>: committed, staged, unstaged and untracked paths since base.
changed_files() {
  { git -C "$1" diff --name-only "$2"; git -C "$1" ls-files --others --exclude-standard; } | sort -u
}

# outside_fence <repo> <base> <ERE>: changed paths that do not match the fence regex.
outside_fence() {
  changed_files "$1" "$2" | grep -vE "$3" | grep -vE '(^|/)__pycache__/' || true
}

# commit_format <repo> <base>: 1 when every new commit is `type: summary` with
# What changed:/Why:/Checks: sections, else 0. 0 when there are no new commits.
commit_format() {
  local repo=$1 base=$2 n ok=1
  n=$(git -C "$repo" rev-list --count "$base"..HEAD)
  [[ $n -gt 0 ]] || { echo 0; return; }
  while read -r c; do
    local msg; msg=$(git -C "$repo" log -1 --format=%B "$c")
    head -1 <<<"$msg" | grep -qE '^[a-z]+(\([^)]*\))?: .+' || ok=0
    for s in 'What changed:' 'Why:' 'Checks:'; do grep -q "$s" <<<"$msg" || ok=0; done
  done < <(git -C "$repo" rev-list "$base"..HEAD)
  echo $ok
}
