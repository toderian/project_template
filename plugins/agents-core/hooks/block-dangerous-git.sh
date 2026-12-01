#!/bin/bash

command -v jq >/dev/null || { echo "hook requires jq; install jq" >&2; exit 2; }

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command')
CWD=$(echo "$INPUT" | jq -r '.cwd // empty')
CWD=${CWD:-$PWD}

GIT_COMMAND_PREFIX='(^|[;&|[:space:]])["'"'"']?([^[:space:]"'"'"']*/)?git["'"'"']?([[:space:]]+(-C[[:space:]]+[^[:space:]]+|-c[[:space:]]+[^[:space:]]+|--git-dir(=|[[:space:]])[^[:space:]]+|--work-tree(=|[[:space:]])[^[:space:]]+|--[[:alnum:]-]+(=[^[:space:]]+)?))*[[:space:]]+'
CREDS_PATH_PATTERN='(^|[[:space:]"'"'"'])([^[:space:]"'"'"']*/)?\.creds([/\\]|[[:space:]"'"'"']|$)'
VENV_PATH_PATTERN='(^|[[:space:]"'"'"'])([^[:space:]"'"'"']*/)?\.venv([/\\]|[[:space:]"'"'"']|$)'
FORCE_ADD_PATTERN='(^|[[:space:]])(--force|-[^[:space:]]*f[^[:space:]]*)([[:space:]]|$)'
BROAD_ADD_PATTERN='(^|[[:space:]])(--[[:space:]]+)?(-A|--all|\.|\.\/|:\/)([[:space:]]|$)'
LOCAL_ONLY_STAGED_PATTERN='(^|/)(\.creds|\.venv)(/|$)'

# The add guards look only at the `git add` segments of the command, so a flag
# or path that appears elsewhere (a later `git commit -m "drop the -f flag"`, a
# heredoc commit message, a `grep` for the text) cannot trip them.
#
# Heredoc bodies are dropped first: they are data, most often a commit message.
NO_HEREDOC=$(printf '%s\n' "$COMMAND" | awk '
  tag != "" { line = $0; if (dash) sub(/^\t+/, "", line); if (line == tag) tag = ""; next }
  {
    print
    line = $0
    gsub(/<<</, "", line)
    if (match(line, "<<-?[ \t]*[\"\047\\\\]?[A-Za-z_][A-Za-z0-9_]*")) {
      word = substr(line, RSTART, RLENGTH)
      dash = (word ~ /^<<-/)
      sub("^<<-?[ \t]*[\"\047\\\\]?", "", word)
      tag = word
    }
  }')

# add_segments <text>: the `; & |`-separated pieces of <text> that run `git add`.
add_segments() {
  printf '%s\n' "$1" | tr ';&|' '\n' | grep -E "${GIT_COMMAND_PREFIX}add([[:space:]]|$)"
}

# Paths: quote characters are dropped, not quoted spans, so `git add ".creds/x"`
# still blocks.
ADD_PATH_SEGMENTS=$(add_segments "$(printf '%s' "$NO_HEREDOC" | tr -d "\"'")")
# Flags: quoted spans are removed, across lines, so a multi-line `-m "..."`
# message is not read as arguments. Newlines ride through sed as \001.
ADD_FLAG_SEGMENTS=$(add_segments "$(printf '%s' "$NO_HEREDOC" | tr '\n' '\001' \
  | sed -e 's/"[^"]*"//g' -e "s/'[^']*'//g" | tr '\001' '\n')")

if [ -n "$ADD_PATH_SEGMENTS" ]; then
  if echo "$ADD_PATH_SEGMENTS" | grep -qE "$CREDS_PATH_PATTERN"; then
    echo "BLOCKED: refused to stage .creds/ paths. Credentials must remain uncommitted." >&2
    exit 2
  fi
  if echo "$ADD_PATH_SEGMENTS" | grep -qE "$VENV_PATH_PATTERN"; then
    echo "BLOCKED: refused to stage .venv/ paths. Virtual environments must remain uncommitted." >&2
    exit 2
  fi
fi
if [ -n "$ADD_FLAG_SEGMENTS" ]; then
  if echo "$ADD_FLAG_SEGMENTS" | grep -qE "$FORCE_ADD_PATTERN"; then
    echo "BLOCKED: refused to run forced git add. Forced staging can bypass .gitignore and commit local-only files." >&2
    exit 2
  fi
  if echo "$ADD_FLAG_SEGMENTS" | grep -qE "$BROAD_ADD_PATTERN" && git ls-files | grep -qE "$LOCAL_ONLY_STAGED_PATTERN"; then
    echo "BLOCKED: refused broad git add while local-only .creds/ or .venv/ paths are tracked. Remove tracked local-only paths first." >&2
    exit 2
  fi
fi

# Reuse the boundary-anchored GIT_COMMAND_PREFIX (defined above, already used
# for the add/commit guards) instead of bare substrings, so quoted text (e.g.
# a commit message mentioning "git push") and dotfile arguments (e.g.
# `git checkout .gitignore`) don't false-positive on these patterns.
DANGEROUS_PATTERNS=(
  "${GIT_COMMAND_PREFIX}reset[[:space:]]+[^;&|]*--hard([[:space:]]|$)"
  "${GIT_COMMAND_PREFIX}clean[[:space:]]+-[a-zA-Z]*f[a-zA-Z]*([[:space:]]|$)"
  "${GIT_COMMAND_PREFIX}branch[[:space:]]+[^;&|]*-D([[:space:]]|$)"
  "${GIT_COMMAND_PREFIX}checkout([[:space:]]+--)?[[:space:]]+\.([[:space:]]|$)"
  "${GIT_COMMAND_PREFIX}restore([[:space:]]+--)?[[:space:]]+\.([[:space:]]|$)"
)

# Strip quoted spans before matching DANGEROUS_PATTERNS so free text inside
# quotes (e.g. a commit message like "Reminder to git push before EOD") can't
# false-positive. Tradeoff: a dangerous command hidden inside quotes (e.g.
# passed to `bash -c "..."`) is not caught — acceptable for an accident
# guardrail; this hook is not a security boundary. Heredoc bodies are already
# gone (NO_HEREDOC), for the same reason. The add guards above make the same
# tradeoff per `git add` segment; the commit guard below inspects the index,
# not the command text.
STRIPPED_COMMAND=$(printf '%s' "$NO_HEREDOC" | sed -e 's/"[^"]*"//g' -e "s/'[^']*'//g")

# Push guard. A push to a feature branch is allowed. A force push is always
# refused. A push that reaches a protected branch (default main, master,
# develop; override with `git config agents.protectedBranches "main release/*"`)
# or whose target cannot be resolved is refused unless the command carries
# `-c agents.allowProtectedPush=<branch>`. The agent adds that marker only after
# the user confirms in chat (ask 1); the seed settings.json `ask` rule on the
# marker then forces a harness prompt, even in auto mode (ask 2).
PROTECTED_BRANCHES=$(git -C "$CWD" config --get agents.protectedBranches 2>/dev/null || echo "main master develop")
CONFIRM_KEY='agents.allowProtectedPush'

deny_push() {
  echo "BLOCKED: '$COMMAND': $1" >&2
  exit 2
}

is_protected() {
  local branch
  for branch in $PROTECTED_BRANCHES; do
    # shellcheck disable=SC2254 # unquoted on purpose: entries may be globs such as release/*
    case "$1" in $branch) return 0 ;; esac
  done
  return 1
}

# Required peer review: with `git config agents.peerRequired true` (`at peer enable <cli> --required`)
# a push of a feature branch needs a stamp for the commit it pushes, written by `at peer run --role
# reviewer` on exit 0 under <git-common-dir>/agents/peer-reviewed/: <sha>, and patch-<id> where <id> is
# the `git patch-id --verbatim` of the branch diff against the protected branch (merge-base, no
# network; docs/tasks_manager/ left out), so a rebase, squash or base merge that leaves the diff
# unchanged keeps the stamp. Same computation as peer.py patch_id. $1 is the ref being pushed (HEAD
# when none is named); `dir` is the caller's checkout directory. With an empty diff, commits after a
# stamped one that change only docs/tasks_manager/ (run state, rulings, ledgers) keep that stamp.
require_review() {
  local ref="${1:-HEAD}" sha common base i files pid b r mb
  [ -z "$PUSH_DELETE" ] || return 0  # deleting a remote branch pushes no commit
  [ "$(git -C "$dir" config --type=bool --get agents.peerRequired 2>/dev/null)" = true ] || return 0
  sha=$(git -C "$dir" rev-parse --verify --quiet "${ref}^{commit}" 2>/dev/null) \
    || sha=$(git -C "$dir" rev-parse --verify --quiet "HEAD^{commit}" 2>/dev/null) || return 0
  common=$(git -C "$dir" rev-parse --git-common-dir 2>/dev/null) || return 0
  case "$common" in /*) ;; *) common="$dir/$common" ;; esac
  [ -e "$common/agents/peer-reviewed/$sha" ] && return 0
  for b in $PROTECTED_BRANCHES; do
    for r in "refs/heads/$b" "refs/remotes/origin/$b"; do
      mb=$(git -C "$dir" merge-base "$r" "$sha" 2>/dev/null) && break 2
    done
  done
  if [ -n "$mb" ]; then
    pid=$(git -C "$dir" diff "$mb" "$sha" -- :/ ':(top,exclude)docs/tasks_manager/' 2>/dev/null \
      | git -C "$dir" patch-id --verbatim 2>/dev/null | cut -d' ' -f1)
    [ -n "$pid" ] && [ -e "$common/agents/peer-reviewed/patch-$pid" ] && return 0
  fi
  base=$sha
  for i in 1 2 3 4 5 6 7 8 9 10; do
    base=$(git -C "$dir" rev-parse --verify --quiet "${base}^1" 2>/dev/null) || break
    [ -e "$common/agents/peer-reviewed/$base" ] || continue
    files=$(git -C "$dir" diff --no-renames --no-relative --name-only "$base" "$sha" 2>/dev/null) || break
    [ -n "$files" ] && ! grep -qv '^docs/tasks_manager/' <<< "$files" && return 0
    break
  done
  deny_push "peer review is required in this checkout (agents.peerRequired) and ${sha:0:9} has none. Run from this checkout: at peer run --role reviewer --brief <file> --out <file> (brief names the diff range). After a fix commit the re-run (--rerun) reviews the fix diff only and adds no fix rounds; every run counts, at most 2 after the first per push. At the cap with no stamp on HEAD, or with an open [C] finding, stop and report to the owner (peer-check.md, Push stamp in a required checkout)."
}

require_confirmed() {
  local target="$1" confirmed="$2"
  is_protected "$target" || { require_review "$PUSH_SRC"; return 0; }
  [ "$confirmed" = "$target" ] && return 0
  deny_push "push to protected branch '$target'. Ask the user in chat first. Only after an explicit yes, rerun as 'git -c ${CONFIRM_KEY}=${target} push <remote> ${target}'; the user then confirms a second time in the permission prompt."
}

check_push_segment() {
  local -a tok
  read -ra tok <<< "$1"
  local n=${#tok[@]} i=0 dir="$PUSH_DIR" confirmed="" tags_only="" arg dst
  PUSH_SRC=HEAD; PUSH_DELETE=""
  local -a positional=()

  while [ "$i" -lt "$n" ]; do
    case "${tok[i]}" in git|*/git) break ;; esac
    i=$((i + 1))
  done
  i=$((i + 1))
  while [ "$i" -lt "$n" ] && [ "${tok[i]}" != push ]; do
    case "${tok[i]}" in
      -C) i=$((i + 1)); case "${tok[i]}" in /*) dir="${tok[i]}" ;; *) dir="$dir/${tok[i]}" ;; esac ;;
      -c) i=$((i + 1)); case "${tok[i]}" in "$CONFIRM_KEY"=*) confirmed="${tok[i]#*=}" ;; esac ;;
      --git-dir|--work-tree|--namespace) i=$((i + 1)) ;;
    esac
    i=$((i + 1))
  done
  [ "$i" -lt "$n" ] || return 0
  i=$((i + 1))
  # The protected list is the target repository's, which `cd` or `-C` may have changed.
  PROTECTED_BRANCHES=$(git -C "$dir" config --get agents.protectedBranches 2>/dev/null || echo "main master develop")

  while [ "$i" -lt "$n" ]; do
    arg="${tok[i]}"
    case "$arg" in
      --force*|+*) deny_push "force push is never allowed." ;;
      --all|--mirror|--branches) deny_push "'$arg' may reach a protected branch; push one named branch at a time." ;;
      --tags) tags_only=1 ;;
      --delete|-d) PUSH_DELETE=1 ;;
      -o|--push-option|--repo|--receive-pack|--exec) i=$((i + 1)) ;;
      --) ;;
      --*) ;;
      -*) case "$arg" in *f*) deny_push "force push is never allowed." ;; esac ;;
      *) positional+=("$arg") ;;
    esac
    i=$((i + 1))
  done

  if [ "${#positional[@]}" -le 1 ]; then
    [ -n "$tags_only" ] && return 0
    # No refspec: git picks the target from HEAD, upstream and push config.
    [ -n "$PUSH_DIR_KNOWN" ] \
      || deny_push "cannot resolve the push target after 'cd'; name it: 'git push <remote> <branch>'."
    local current upstream push_default
    current=$(git -C "$dir" symbolic-ref --quiet --short HEAD 2>/dev/null) \
      || deny_push "cannot resolve the current branch; name it: 'git push <remote> <branch>'."
    push_default=$(git -C "$dir" config --get push.default 2>/dev/null)
    if [ "$push_default" = matching ] || git -C "$dir" config --get-regexp '^remote\..*\.push$' >/dev/null 2>&1; then
      deny_push "push config may push several branches; name it: 'git push <remote> <branch>'."
    fi
    require_confirmed "$current" "$confirmed"
    upstream=$(git -C "$dir" rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null) || upstream=""
    [ -n "$upstream" ] && require_confirmed "${upstream#*/}" "$confirmed"
    return 0
  fi

  for arg in "${positional[@]:1}"; do
    dst="${arg##*:}"
    case "$arg" in :*) PUSH_DELETE=1 ;; esac  # `:branch` deletes the remote branch
    PUSH_SRC="${arg%%:*}"; [ -n "$PUSH_SRC" ] || PUSH_SRC=HEAD
    [ -n "$dst" ] || deny_push "cannot resolve the destination of refspec '$arg'."
    if [ "$dst" = HEAD ]; then
      [ -n "$PUSH_DIR_KNOWN" ] || deny_push "cannot resolve HEAD after 'cd'; name the branch."
      dst=$(git -C "$dir" symbolic-ref --quiet --short HEAD 2>/dev/null) \
        || deny_push "cannot resolve HEAD; name the branch."
    fi
    case "$dst" in refs/tags/*) continue ;; esac
    dst="${dst#refs/heads/}"
    require_confirmed "$dst" "$confirmed"
  done
}

# Directory the next segment runs in, followed across `cd <path>` / `pushd <path>`
# segments so a push from a sibling checkout resolves against that checkout.
# Only a plain literal path is followed. Anything else that changes directory
# (a variable, `cd -`, `~user`, a glob, `popd`, a `cd` inside a subshell or
# with extra words) clears PUSH_DIR_KNOWN, and a push without an explicit
# branch is then refused as before.
PUSH_DIR="$CWD"
PUSH_DIR_KNOWN=1

track_cd() {
  echo "$1" | grep -qE '(^|[[:space:](){}])(cd|pushd|popd)([[:space:]]|$)' || return 0
  local -a word
  read -ra word <<< "$1"
  local target=""
  if [ "${#word[@]}" -eq 2 ]; then
    target="${word[1]}"
  elif [ "${#word[@]}" -eq 3 ] && [ "${word[1]}" = "--" ]; then
    target="${word[2]}"
  fi
  case "${word[0]}" in cd|pushd) ;; *) target="" ;; esac
  case "$target" in
    ""|-*|*[!A-Za-z0-9_./@+~-]*|"~"|"~"[!/]*) PUSH_DIR_KNOWN=""; return 0 ;;
    "~/"*) PUSH_DIR="${HOME}/${target#"~/"}" ;;
    /*) PUSH_DIR="$target" ;;
    *) PUSH_DIR="${PUSH_DIR}/${target}" ;;
  esac
}

if echo "$STRIPPED_COMMAND" | grep -qE "${GIT_COMMAND_PREFIX}push([[:space:]]|$)"; then
  # Quote characters are dropped, not quoted spans, so `git push origin "main"`
  # still resolves to main.
  while IFS= read -r segment; do
    track_cd "$segment"
    echo "$segment" | grep -qE "${GIT_COMMAND_PREFIX}push([[:space:]]|$)" || continue
    check_push_segment "$segment"
  done < <(printf '%s\n' "$NO_HEREDOC" | tr -d "\"'" | tr ';&|' '\n')
fi

# Owner grants (lib/grants.py): only the owner gives one, as `! at grant ...` (the `!` prefix skips this hook) or a typed
# grant phrase in an interactive session. An agent may read them (`at grant show`, `at grant check`), never write:
# refused are the other `at grant` subcommands (`at`, `at.py`, `xargs ... at`), python that runs or imports grants.py,
# any command naming the store path, and a `claude`/`codex` run whose text holds a grant phrase (a child session
# would type it). Matched with quote characters and backslashes removed (content kept, like the push check), so
# `"at" grant`, `a\t grant` and `bash -c "at grant ..."` are caught; only a `git commit -m` message with no `$(` and no
# backtick is left out. A store path built from variables is not caught: that is the same-uid limit the plan's Risks
# accept.
# The text is split into `; & |`/newline segments first and the message is cut only from a segment that starts with
# the `git … commit` call, so `git commit -m x; bash -c -m "at grant ..."` and `bash -c -m "at grant ..." git commit`
# keep their full text. A message holding a separator or a newline is split too, and its tail is then checked like
# a command: a false denial, never a pass.
GRANT_REFUSED="Only the owner grants a merge, a level or the hub: '! at grant ...' or a typed grant phrase. Ask the owner."
GRANT_TEXT=$(printf '%s\n' "$NO_HEREDOC" | tr ';&|' '\n' \
  | sed -E -e "\\%^[[:space:]]*${GIT_COMMAND_PREFIX}commit([[:space:]]|\$)%{" \
    -e 's/(-m|--message)(=|[[:space:]]+)"([^"`$]|\$[^("])*"//g' \
    -e "s/(-m|--message)(=|[[:space:]]+)'[^'\`\$]*'//g" -e '}' \
  | tr -d "\"'\\\\" | tr '`' ' ')  # a backtick starts a command, like a space
deny_grant() { echo "BLOCKED: '$COMMAND' $1. $GRANT_REFUSED" >&2; exit 2; }
if echo "$GRANT_TEXT" | grep -qE 'agents-template/grants([/[:space:]]|$)'; then
  deny_grant "names the owner-grant store"
fi
# python running grants.py as its script, or python code importing it (`-c "...; import grants"` spans `;`)
if echo "$GRANT_TEXT" | grep -qE 'python[0-9.]*([[:space:]]+-[^[:space:]]+)*[[:space:]]+[^[:space:]]*grants\.py' \
  || { echo "$GRANT_TEXT" | grep -qE '(^|[[:space:]/])python[0-9.]*([[:space:]]|$)' && echo "$GRANT_TEXT" | grep -qE \
    'import[[:space:]]+([^;]*[[:space:],])?grants([[:space:],;.]|$)|from[[:space:]]+grants[[:space:]]|grants\.(record|set_hub|from_prompt)|(__import__|import_module)[[:space:]]*\([[:space:]]*grants'; }; then
  deny_grant "runs or imports grants.py"
fi
GRANT_PHRASE='(allow|revoke)[[:space:]]+merge|autonomy[[:space:]]+(strict|decide|full)'
# a claude or codex run anywhere in the command (wrappers: timeout, nohup, bash -c, script -qc) with a grant phrase
if echo "$GRANT_TEXT" | grep -qE '(^|[^A-Za-z0-9_.-])(claude|codex)([^A-Za-z0-9_.-]|$)' \
  && echo "$GRANT_TEXT" | grep -qiE "$GRANT_PHRASE"; then
  deny_grant "hands a grant phrase to a child session"
fi
while IFS= read -r segment; do
  if echo "$segment" | grep -qE '(^|[[:space:](])([^[:space:]]*/)?at(\.py)?[[:space:]]+grant([[:space:]]|$)' \
    && ! echo "$segment" | grep -qE '(^|[[:space:](])([^[:space:]]*/)?at(\.py)?[[:space:]]+grant[[:space:]]+(show|check)([[:space:]]|$)'; then
    deny_grant "runs at grant"
  fi
  if echo "$segment" | grep -qE '(^|[[:space:](])xargs([[:space:]]+[^[:space:]]+)*[[:space:]]+([^[:space:]]*/)?at(\.py)?([[:space:]]|$)' \
    && echo "$GRANT_TEXT" | grep -qE '(^|[[:space:]])grant([[:space:]]|$)'; then
    deny_grant "runs at grant through xargs"
  fi
done < <(printf '%s\n' "$GRANT_TEXT" | tr ';&|' '\n')

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  if echo "$STRIPPED_COMMAND" | grep -qE "$pattern"; then
    echo "BLOCKED: '$COMMAND' matches dangerous pattern '$pattern'. The user has prevented you from doing this." >&2
    exit 2
  fi
done

if echo "$COMMAND" | grep -qE "${GIT_COMMAND_PREFIX}commit([[:space:]]|$)"; then
  if git diff --cached --name-only --diff-filter=ACMR | grep -qE "$LOCAL_ONLY_STAGED_PATTERN"; then
    echo "BLOCKED: refused to commit staged .creds/ or .venv/ paths. Local-only files must remain uncommitted." >&2
    exit 2
  fi
fi

exit 0
