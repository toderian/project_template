#!/bin/bash

command -v jq >/dev/null || { echo "hook requires jq; install jq" >&2; exit 2; }

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command')
CWD=$(echo "$INPUT" | jq -r '.cwd // empty')
CWD=${CWD:-$PWD}
SID=$(echo "$INPUT" | jq -r '.session_id // empty' 2>/dev/null | tr -cd 'A-Za-z0-9._-')
AGENT_ID=$(echo "$INPUT" | jq -r '.agent_id // empty' 2>/dev/null)  # set in a subagent, which shares its parent's session id
GUARD_DIR="${AGENTS_RUN_GUARD_DIR:-${XDG_STATE_HOME:-${HOME}/.local/state}/agents-template/run-guard}"

# Every python call runs isolated (-I): the session directory is never on sys.path, so a repository's own `json.py` or
# `shlex.py` cannot run inside the hook and answer for it. lib_py <file> [args]: a lib/ script with lib/ importable.
lib_py() {
  python3 -I -c 'import runpy, sys; del sys.argv[0]; sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0]); runpy.run_path(sys.argv[0], run_name="__main__")' \
    "$(dirname "${BASH_SOURCE[0]}")/../lib/$1" "${@:2}"
}

# The one form of an agent's lease push (own_lease_push): the whole command, nothing before or after it but `2>&1` and
# a `| tail -<n>` or `| cat`.
TRIMMED=$COMMAND
TRIMMED=${TRIMMED#"${TRIMMED%%[![:space:]]*}"}
TRIMMED=${TRIMMED%"${TRIMMED##*[![:space:]]}"}
OWN_B=""
OWN_RE='^git push ([A-Za-z0-9._/-]+) --force-with-lease=([A-Za-z0-9._/-]+):([0-9a-f]{40}) ([A-Za-z0-9._/-]+)( 2>&1)?( \| (tail -[0-9]+|cat))?$'
if [[ "$TRIMMED" =~ $OWN_RE ]] && [ "${BASH_REMATCH[2]}" = "${BASH_REMATCH[4]}" ] && [[ "${BASH_REMATCH[1]}" != -* ]]; then
  OWN_REMOTE=${BASH_REMATCH[1]} OWN_B=${BASH_REMATCH[2]} OWN_SHA=${BASH_REMATCH[3]}
fi

# run_armed: this session armed the run guard and its run is not DONE (lib/run-open.sh); without the lib, a marker file
# alone counts (fail closed for the fences that use it).
run_armed() {
  if . "$(dirname "${BASH_SOURCE[0]}")/lib/run-open.sh" 2>/dev/null; then
    run_guard_armed "$SID"
  else
    [ -n "$SID" ] && [ -f "$GUARD_DIR/$SID" ]
  fi
}

GIT_COMMAND_PREFIX='(^|[;&|[:space:]])["'"'"']?([^[:space:]"'"'"']*/)?git["'"'"']?([[:space:]]+(-C[[:space:]]+[^[:space:]]+|-c[[:space:]]+[^[:space:]]+|--git-dir(=|[[:space:]])[^[:space:]]+|--work-tree(=|[[:space:]])[^[:space:]]+|--[[:alnum:]-]+(=[^[:space:]]+)?))*[[:space:]]+'
CREDS_PATH_PATTERN='(^|[[:space:]"'"'"'])([^[:space:]"'"'"']*/)?\.creds([/\\]|[[:space:]"'"'"']|$)'
VENV_PATH_PATTERN='(^|[[:space:]"'"'"'])([^[:space:]"'"'"']*/)?\.venv([/\\]|[[:space:]"'"'"']|$)'
# `--force`, or a short-flag cluster holding f (`-f`, `-Af`); a long option such as `--pathspec-from-file` is no cluster
FORCE_ADD_PATTERN='(^|[[:space:]])(--force|-[[:alpha:]]*f[[:alpha:]]*)([[:space:]]|$)'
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

# split_segments <text>: the `; & |`/newline-separated pieces of <text>, split only outside quotes, so the `|` of
# `grep -E "a|$b"` stays inside its piece. Quoting is kept; a newline inside quotes becomes a space. A backslash
# escapes the next character outside single quotes (and inside `$'...'`). Exit 3 when a quote is left open.
split_segments() {
  printf '%s\n' "$1" | awk '
    { buf = buf (NR > 1 ? "\n" : "") $0 }
    END {
      q = ""; seg = ""; n = length(buf)
      for (i = 1; i <= n; i++) {
        c = substr(buf, i, 1)
        if (c == "\n" && q != "") c = " "
        if (q == "S") { if (c == "\047") q = ""; seg = seg c; continue }
        if (c == "\\" && i < n) { d = substr(buf, ++i, 1); seg = seg c (d == "\n" ? " " : d); continue }
        if (q == "A") { if (c == "\047") q = ""; seg = seg c; continue }
        if (q == "D") { if (c == "\"") q = ""; seg = seg c; continue }
        if (c == "\"") q = "D"
        else if (c == "\047") q = (substr(seg, length(seg)) == "$") ? "A" : "S"
        else if (c == ";" || c == "&" || c == "|" || c == "\n") { print seg; seg = ""; continue }
        seg = seg c
      }
      print seg
      if (q != "") exit 3
    }'
}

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
# Three spellings of a command word the strip would hide are normalised first: a quoted `"git" push`, and `(git`, `$(git`
# or a backtick before git. `bash -c`, `sh -c` and `eval` with a push inside are refused outright (fences below).
GIT_TEXT=$(printf '%s' "$NO_HEREDOC" | sed -E -e "s/(^|[^A-Za-z0-9_.\"'-])[\"']git[\"'][[:space:]]+push/\1git push/g" -e 's/([(`])git[[:space:]]/\1 git /g')
STRIPPED_COMMAND=$(printf '%s' "$GIT_TEXT" | sed -e 's/"[^"]*"//g' -e "s/'[^']*'//g")

# Push guard. A force push is always refused. Any other push is answered by the owner's
# per-repo rules file (lib/git_rules.py): allow, ask (PARKED) or deny (BLOCKED); an agent
# can add no override, since under a bypass permission mode nothing would stop it.
# PROTECTED_BRANCHES (`git config agents.protectedBranches`) still feeds the stack-lease and review gates.
PROTECTED_BRANCHES=$(git -C "$CWD" config --get agents.protectedBranches 2>/dev/null || echo "main master develop")

deny_push() {
  echo "BLOCKED: '$COMMAND': $1" >&2
  exit 2
}

NO_FORCE="force push is never allowed. The one form for your own run's branch, as the whole command: git push <remote> --force-with-lease=<branch>:<40-hex sha of refs/remotes/<remote>/<branch>> <branch> (optionally 2>&1 and | tail -<n>)."

deny_literal() { deny_push "cannot tell which branch '$1' reaches; write the branch name literally (letters, digits and . _ / - only: no variable, quote trick or redirect) as a plain name ('git push <remote> <branch>')."; }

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
# reviewer` on a clean PASS, or by `at peer cap` once the runs are spent, under <git-common-dir>/agents/peer-reviewed/: <sha>, and patch-<id> where <id> is
# the `git patch-id --verbatim` of the branch diff against the protected branch (merge-base, no
# network; docs/tasks_manager/ left out), so a rebase, squash or base merge that leaves the diff
# unchanged keeps the stamp. Same computation as peer.py patch_id. $1 is the ref being pushed (HEAD
# when none is named); `dir` is the caller's checkout directory. With an empty diff, commits after a
# stamped one that change only docs/tasks_manager/ (run state, rulings, ledgers) keep that stamp.
project_push_review() {
  [ -z "$PUSH_DELETE" ] || return 0
  local reason
  reason=$(lib_py push_policy.py "$dir" "${1:-HEAD}" "$2" "$PUSH_REMOTE" 2>&1) \
    || deny_push "$reason"
}

require_review() {
  local ref="${1:-HEAD}" sha common base i files pid b r mb
  [ -z "$PUSH_DELETE" ] || return 0  # deleting a remote branch pushes no commit
  # Read as a string, like peer.py mode(): unset, warn and the off words let the push through (warn is reported by
  # `at peer run`, never refused here); any other value blocks, so a typo does not open the gate.
  local required
  required=$(git -C "$dir" config --get agents.peerRequired 2>/dev/null | tr '[:upper:]' '[:lower:]')
  case "$required" in ""|warn|false|0|no|off) return 0 ;; esac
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
  deny_push "peer review is required in this checkout (agents.peerRequired) and ${sha:0:9} has no stamp. Run from this checkout: at peer run --role reviewer --brief <file> --out <file inside a run folder or .local/> (brief names the diff range). Only a clean PASS writes the stamp. After a fix commit, re-run with --rerun on the fix diff; a push gate holds three saved replies. With the runs spent and no PASS, file each open finding as a follow-up task, then: at peer cap --report <last reply> --followup <ID>... (peer-check.md, Push stamp in a required checkout)."
}

# Required check: when the pushed commit carries `.agents/checks.json`, the push needs the stamp `at check` writes
# on a pass under <git-common-dir>/agents/checked/<sha> (lib/check.py): the list's commands ran and every flag on the
# added code has a written reason. The stamp is for that exact commit; a new commit runs the check again. The owner
# switches the gate off for a checkout with `git config agents.checkRequired false`.
require_check() {
  local ref="${1:-HEAD}" sha common off
  [ -z "$PUSH_DELETE" ] || return 0
  off=$(git -C "$dir" config --get agents.checkRequired 2>/dev/null | tr '[:upper:]' '[:lower:]')
  case "$off" in false|0|no|off) return 0 ;; esac
  sha=$(git -C "$dir" rev-parse --verify --quiet "${ref}^{commit}" 2>/dev/null) \
    || sha=$(git -C "$dir" rev-parse --verify --quiet "HEAD^{commit}" 2>/dev/null) || return 0
  git -C "$dir" cat-file -e "${sha}:.agents/checks.json" 2>/dev/null || return 0
  common=$(git -C "$dir" rev-parse --git-common-dir 2>/dev/null) || return 0
  case "$common" in /*) ;; *) common="$dir/$common" ;; esac
  [ -e "$common/agents/checked/$sha" ] && return 0
  deny_push "this checkout has a check list (.agents/checks.json) and ${sha:0:9} has no passing check. Check out that commit with a clean tree and run: at check. It runs the list's commands and flags added code nothing uses; fix what it reports (delete or wire the code, or add an accept entry with a reason), commit, run it again, then push. Only the owner switches the gate off (git config agents.checkRequired false)."
}

# plain_branch <b>: a short branch name git reads as refs/heads/<b> and nothing else. A ref path (`refs/heads/main`,
# `heads/main`, `tags/v1`, `origin/main`, any `<remote>/…` of the checkout `dir`) or `HEAD`/`@` would reach another ref
# than the name the checks below compare. The push itself pins the destination to refs/heads/<b> too.
plain_branch() {
  [[ "$1" =~ ^[A-Za-z0-9._/-]+$ ]] || return 1  # a word the shell rewrites ($B, "$B", main), >x) is not the name git gets
  case "$1" in refs/*|heads/*|tags/*|notes/*|remotes/*|origin/*|HEAD|-*) return 1 ;; esac
  case "$1" in */*) git -C "$dir" remote 2>/dev/null | grep -qxF "${1%%/*}" && return 1 ;; esac
  [ "$(git check-ref-format --branch "$1" 2>/dev/null)" = "$1" ]
}

# stack_lease_ok <branch> [remote] [own]: a force push of a run's own branch, `at pr stack --push` (plan
# owner-grants-and-merge, D7) or, with `own`, an agent's lease push (own_lease_push). True only when <branch> is a plain branch name, the push directory is known and its
# origin/HEAD resolves, this session's run is armed, <branch> is named in a `Stack:` line of one of its state files,
# and it is not the default (origin/HEAD), an integration (.config/repos.project.md of the state file's checkout) or
# a protected branch. `own` also accepts `Created: <branch> <git common dir>`, the line a tool writes when the run
# itself creates the branch; the frontmatter `branch:` and the reflog prove no such thing. `dir` is the caller's checkout directory.
stack_lease_ok() {
  local b="$1" remote="${2:-origin}" kind a c st root head made=""
  plain_branch "$b" && [ -n "$PUSH_DIR_KNOWN" ] || return 1
  is_protected "$b" && return 1
  head=$(git -C "$dir" symbolic-ref --quiet --short "refs/remotes/$remote/HEAD" 2>/dev/null) || return 1
  [ "$head" = "$remote/$b" ] && return 1
  run_armed || return 1
  if [ -n "${3:-}" ]; then
    made=$(cd "$dir" 2>/dev/null && cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P) || return 1
    made="Created: $b $made"
  fi
  while IFS=$'\t' read -r kind a c || [ -n "$kind" ]; do
    case "$kind" in
      task) st="$a/docs/tasks_manager/_runs/${c%$'\r'}/state.md" ;;
      state) st="${a%$'\r'}" ;;
      *) continue ;;
    esac
    awk -v b="$b" -v made="$made" '($1 == "Stack:" && $2 == b) || (made != "" && $0 == made) { f = 1 }
      END { exit !f }' "$st" 2>/dev/null || continue
    root=$(git -C "$(dirname "$st")" rev-parse --show-toplevel 2>/dev/null) || return 1
    awk -F'|' -v b="$b" '{ for (i = 2; i < NF; i++) { v = $i; gsub(/^[ \t`]+|[ \t`]+$/, "", v)
        if (v == "Integration branch") col = i; else if (col && i == col && v == b) f = 1 } } END { exit !f }' \
      "$root/.config/repos.project.md" 2>/dev/null && return 1
    return 0
  done < "$GUARD_DIR/$SID"
  return 1
}

# push_verdict <branch>: PUSH_VERDICT (allow|ask|deny), PUSH_RULE and PUSH_KEY for the push destination. The repo is read
# from where the push really goes (the url, else `git remote get-url --push --all`, else the `@{push}` remote); the
# strictest answer wins. A path, no destination, an unknown remote, a push after `cd` of an unknown directory or a shape
# that can change the target (PUSH_SHAPE) is unresolved: the strictest verdict of every rule for the branch (git_rules.py, `-`).
push_verdict() {
  local -a urls=()
  local r u k out n rank=-1
  if [ -z "$PUSH_SHAPE" ] && [ -n "$PUSH_DIR_KNOWN" ]; then
    r="$PUSH_REMOTE"
    [ -n "$r" ] || { r=$(git -C "$dir" rev-parse --symbolic-full-name '@{push}' 2>/dev/null) && r="${r#refs/remotes/}" && r="${r%%/*}"; }
    case "$r" in
      "") ;;
      *://*|*@*:*) urls=("$r") ;;
      /*|./*|../*|*/*) ;;
      *) mapfile -t urls < <(git -C "$dir" remote get-url --push --all "$r" 2>/dev/null) ;;
    esac
  fi
  for u in "${urls[@]:--}"; do
    out=$(lib_py git_rules.py check "$u" push "$1" 2>/dev/null) || out=$'deny\tthe git rules reader failed'
    case "${out%%$'\t'*}" in allow) n=0 ;; ask) n=1 ;; *) n=2 ;; esac
    case "$u" in *://*@*) k="${u%%://*}://${u#*@}" ;; *) k=$u ;; esac  # the key reaches files and the owner's notice: no userinfo
    if [ "$n" -gt "$rank" ]; then rank=$n; PUSH_RULE="${out#*$'\t'}"; PUSH_KEY="push|$k|$1"; fi
  done
  case "$rank" in 0) PUSH_VERDICT=allow ;; 1) PUSH_VERDICT=ask ;; *) PUSH_VERDICT=deny ;; esac
}

# require_confirmed <branch>: the owner's git rules (`at grant rule`, lib/git_rules.py) decide. allow: the review gates
# run. deny: BLOCKED. ask: the push passes once on the owner's yes (a one-use grant, lib/grants.py); without one it is
# parked: PARKED: refusal, a pending entry for the owner's next plain yes. Under `ask` a subagent, a session with no id or
# one the owner never types in only gets the refusal (park writes nothing). Never an `ask` decision to the harness: Codex
# runs the command on one.
require_confirmed() {
  local def a d refs=("$1") at_cmd="python3 '$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/at.py' grant rule . push $1 allow"  # refs: the branch and the tags of this push, for the owner's yes that names one
  for a in "${positional[@]:1}"; do d="${a##*:}"; case "$d" in refs/tags/*) refs+=("${d#refs/tags/}") ;; esac; done
  plain_branch "$1" || deny_literal "$1"
  push_verdict "$1"
  PUSH_KEY="$PUSH_KEY${refs[1]:+|${refs[*]:1}}"  # the yes binds to the whole command: its tags too
  if [ -n "$PUSH_DELETE" ]; then  # a rule never opens the deletion of the default branch or of a branch a rule names
    def=$(git -C "$dir" symbolic-ref --quiet --short "refs/remotes/${PUSH_REMOTE:-origin}/HEAD" 2>/dev/null)
    if [ -n "$PUSH_SHAPE" ] || [ -z "$PUSH_DIR_KNOWN" ] || [ -z "$def" ] || [ "${def#*/}" = "$1" ] || [ "${PUSH_RULE##* }" = "$1" ]; then
      deny_push "deleting '$1' is refused: it may be the default branch, or a rule names it (the remote's default branch must resolve: git remote set-head <remote> --auto)."
    fi
    case "$1" in main|master|develop) deny_push "deleting '$1' is refused." ;; esac
  fi
  case "$PUSH_VERDICT" in
    deny) deny_push "git rule ($PUSH_RULE) denies this push. Do not retry; the owner changes it with: ! $at_cmd (agents-core:git-discipline)." ;;
    ask)
      if [ -z "$AGENT_ID" ] && lib_py grants.py yes peek "$SID" "$PUSH_KEY"; then
        project_push_review "$PUSH_SRC" "$1"; require_review "$PUSH_SRC"; require_check "$PUSH_SRC"
        lib_py grants.py yes take "$SID" "$PUSH_KEY" || deny_push "the owner's yes for this push was just used."
        return 0
      fi
      local why="no owner can answer in this session (a subagent, a headless or peer run)"
      [ -z "$AGENT_ID" ] && why=$(lib_py grants.py park "$SID" "$PUSH_KEY" "${refs[@]}")
      local hint="Write 'Needs you: push to $1' in chat, park this push, go on with work that does not need it; on the owner's plain yes, retry it once."
      [ -z "$why" ] || hint="$why: park this push, report it at the end; the parent session pushes it."
      echo "PARKED: '$COMMAND': git rule ($PUSH_RULE) asks the owner before this push. $hint To change the rule, the owner runs: ! $at_cmd" >&2
      exit 2 ;;
  esac
  project_push_review "$PUSH_SRC" "$1"
  require_review "$PUSH_SRC"
  require_check "$PUSH_SRC"
}

# own_lease_push <remote> <branch> <sha> <refspec>: an agent's one force push of its own branch after a rebase or amend,
# `git push <remote> --force-with-lease=<branch>:<sha> <refspec>`. Every condition is checked locally (no network) and one
# that cannot be established denies: <sha> is what the remote-tracking ref holds; the refspec targets <branch>, which is
# checked out; an armed run of this session created it (stack_lease_ok); the git rules allow a plain push; and the newest
# entry of the remote-tracking ref's reflog is this checkout's own push of <sha>, so a fetched commit is never dropped.
# simplicity: a branch whose pull request is already merged is not detected (no local record); revisit when one is kept.
own_lease_push() {
  local PUSH_REMOTE="$1" b="$2" sha="$3" spec="$4" PUSH_SHAPE="$ENV_SHAPE"
  local why="force push refused"
  plain_branch "$b" && [ -n "$PUSH_DIR_KNOWN" ] && [ -z "$PUSH_SHAPE" ] \
    || deny_push "$why: the branch, the directory or the push target cannot be resolved."
  [[ "$PUSH_REMOTE" =~ ^[A-Za-z0-9._-]+$ ]] && git -C "$dir" config --get "remote.$PUSH_REMOTE.url" >/dev/null 2>&1 \
    || deny_push "$why: '$PUSH_REMOTE' is not a configured remote."
  case "$spec" in "$b"|"$b:$b"|"$b:refs/heads/$b"|"HEAD:$b"|"HEAD:refs/heads/$b"|"refs/heads/$b:refs/heads/$b") ;;
    *) deny_push "$why: the refspec must push '$b' to '$b'." ;; esac
  [ "$(git -C "$dir" symbolic-ref --quiet HEAD 2>/dev/null)" = "refs/heads/$b" ] \
    || deny_push "$why: '$b' is not the checked-out branch."
  case "$(git -C "$dir" config --get push.default 2>/dev/null)" in matching|upstream|tracking) deny_push "$why: push.default may change the target." ;; esac
  git -C "$dir" config --get-regexp '^remote\..*\.(push|mirror)$' >/dev/null 2>&1 && deny_push "$why: push config may change the target."
  PROTECTED_BRANCHES="$(git -C "$dir" config --get agents.protectedBranches 2>/dev/null) main master develop"
  stack_lease_ok "$b" "$PUSH_REMOTE" own \
    || deny_push "$why: no armed run of this session records creating '$b' (a Stack: line), or it is a default, integration or protected branch."
  [ "$(git -C "$dir" rev-parse --verify --quiet "refs/remotes/$PUSH_REMOTE/$b" 2>/dev/null)" = "$sha" ] \
    || deny_push "$why: the lease sha is not refs/remotes/$PUSH_REMOTE/$b."
  [ "$(git -C "$dir" reflog show -n 1 --format='%H %gs' "refs/remotes/$PUSH_REMOTE/$b" 2>/dev/null)" = "$sha update by push" ] \
    || deny_push "$why: ${sha:0:9} did not reach refs/remotes/$PUSH_REMOTE/$b by a push from this checkout (fetched or pulled: someone else's commit?)."
  push_verdict "$b"
  [ "$PUSH_VERDICT" = allow ] || deny_push "$why: git rule ($PUSH_RULE) does not allow a plain push of '$b'."
  project_push_review "$b" "$b"
  require_review "$b"
  require_check "$b"
}

check_push_segment() {
  local -a tok
  read -ra tok <<< "$1"
  local n=${#tok[@]} i=0 dir="$PUSH_DIR" tags_only="" arg dst
  local PUSH_REMOTE="" delete_all="" PUSH_SHAPE="$ENV_SHAPE"
  PUSH_SRC=HEAD; PUSH_DELETE=""
  local -a positional=()
  local lease_branch=""
  if [ -n "$OWN_B" ]; then own_lease_push "$OWN_REMOTE" "$OWN_B" "$OWN_SHA" "$OWN_B"; return 0; fi

  # The one force push allowed, its destination pinned to a branch (stack_lease_ok): exactly
  # `git push --force-with-lease=refs/heads/<b>:<sha> origin <b>:refs/heads/<b>`, the same <b> three times.
  if [[ "$1" =~ ^[[:space:]]*git[[:space:]]+push[[:space:]]+--force-with-lease=refs/heads/([A-Za-z0-9._/-]+):([0-9a-f]{40})[[:space:]]+origin[[:space:]]+([A-Za-z0-9._/-]+):refs/heads/([A-Za-z0-9._/-]+)[[:space:]]*$ ]] \
    && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[3]}" ] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[4]}" ]; then
    lease_branch="${BASH_REMATCH[1]}"
  fi
  if [ -n "$lease_branch" ]; then
    PROTECTED_BRANCHES=$(git -C "$dir" config --get agents.protectedBranches 2>/dev/null || echo "main master develop")
    stack_lease_ok "$lease_branch" || deny_push "force push is never allowed; the one exception is 'at pr stack --push' of a plain branch name in a Stack: line of this session's armed run (not the default, an integration or a protected branch), from a checkout whose origin/HEAD resolves (git remote set-head origin --auto). $NO_FORCE"
    PUSH_REMOTE=origin
    project_push_review "$lease_branch" "$lease_branch"
    require_review "$lease_branch"
    require_check "$lease_branch"
    return 0
  fi

  while [ "$i" -lt "$n" ]; do
    case "${tok[i]}" in
      git|*/git) break ;;
      timeout) [[ "${tok[i+1]:-}" =~ ^[0-9.]+[smhd]?$ ]] && i=$((i + 1)) || PUSH_SHAPE=1 ;;
      nice) [ "${tok[i+1]:-}" = -n ] && [[ "${tok[i+2]:-}" =~ ^-?[0-9]+$ ]] && i=$((i + 2)) ;;
      time|command|env) ;;  # wrappers that leave the push as it reads
      *) PUSH_SHAPE=1 ;;  # any other word before git (`VAR=x`, `env -i`, `sudo`): the push may not be what it reads like
    esac
    i=$((i + 1))
  done
  i=$((i + 1))
  while [ "$i" -lt "$n" ] && [ "${tok[i]}" != push ]; do
    case "${tok[i]}" in
      -C) i=$((i + 1)); case "${tok[i]}" in /*) dir="${tok[i]}" ;; *) dir="$dir/${tok[i]}" ;; esac ;;
      -c|--config-env|--git-dir|--work-tree) PUSH_SHAPE=1; i=$((i + 1)) ;;
      --config-env=*|--git-dir=*|--work-tree=*) PUSH_SHAPE=1 ;;
      --namespace) i=$((i + 1)) ;;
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
      --force*|+*) deny_push "$NO_FORCE" ;;
      --all|--mirror|--branches) deny_push "'$arg' may reach a protected branch; push one named branch at a time." ;;
      --tags) tags_only=1 ;;
      --delete|-d) delete_all=1 ;;
      --repo) i=$((i + 1)); PUSH_REMOTE="${tok[i]}" ;;
      --repo=*) PUSH_REMOTE="${arg#--repo=}" ;;
      -o|--push-option|--receive-pack|--exec) i=$((i + 1)) ;;
      --) ;;
      --*) ;;
      -*) case "$arg" in *f*) deny_push "$NO_FORCE" ;; *d*) delete_all=1 ;; esac ;;
      '>'|'>>'|'<'|[0-9]'>'|[0-9]'>>') i=$((i + 1)) ;;  # a bare redirect operator: its file name is no refspec
      '>'*|[0-9]'>'*|'<'*) ;;  # a redirect
      *) positional+=("$arg") ;;
    esac
    i=$((i + 1))
  done

  if [ -n "$PUSH_REMOTE" ]; then
    positional=("$PUSH_REMOTE" "${positional[@]}")
  else
    PUSH_REMOTE="${positional[0]:-}"
  fi
  PUSH_DELETE="$delete_all"
  if [ "${#positional[@]}" -le 1 ]; then
    [ -n "$tags_only" ] && return 0
    # No refspec: git picks the target from HEAD, upstream and push config.
    [ -n "$PUSH_DIR_KNOWN" ] \
      || deny_push "cannot resolve the push target after 'cd'; name it: 'git push <remote> <branch>'."
    local current upstream push_default
    current=$(git -C "$dir" symbolic-ref --quiet --short HEAD 2>/dev/null) \
      || deny_push "cannot resolve the current branch; name it: 'git push <remote> <branch>'."
    push_default=$(git -C "$dir" config --get push.default 2>/dev/null)
    if [ "$push_default" = matching ] || git -C "$dir" config --get-regexp '^remote\..*\.(push|mirror)$' >/dev/null 2>&1; then
      deny_push "push config may push several branches; name it: 'git push <remote> <branch>'."
    fi
    require_confirmed "$current"
    upstream=$(git -C "$dir" rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null) || upstream=""
    [ -n "$upstream" ] && [ "${upstream#*/}" != "$current" ] && require_confirmed "${upstream#*/}"
    return 0
  fi

  for arg in "${positional[@]:1}"; do
    PUSH_DELETE="$delete_all"
    dst="${arg##*:}"
    case "$arg" in :*) PUSH_DELETE=1 ;; esac  # `:branch` deletes the remote branch
    PUSH_SRC="${arg%%:*}"; [ -n "$PUSH_SRC" ] || PUSH_SRC=HEAD
    [ -n "$dst" ] || deny_push "cannot resolve the destination of refspec '$arg'."
    [[ "$arg" =~ ^[A-Za-z0-9._/:-]+$ ]] || deny_literal "$arg"
    if [ "$dst" = HEAD ]; then
      [ -n "$PUSH_DIR_KNOWN" ] || deny_push "cannot resolve HEAD after 'cd'; name the branch."
      dst=$(git -C "$dir" symbolic-ref --quiet --short HEAD 2>/dev/null) \
        || deny_push "cannot resolve HEAD; name the branch."
    fi
    case "$dst" in refs/tags/*) continue ;; esac
    dst="${dst#refs/heads/}"
    require_confirmed "$dst"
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
  # a GIT_*= assignment, `export` or `declare -x` anywhere in the command can change where a push goes
  ENV_SHAPE=""
  echo "$NO_HEREDOC" | grep -qE 'GIT_[A-Z_]*=|(^|[[:space:];&|(])(export|declare[[:space:]]+-x)([[:space:]]|$)' && ENV_SHAPE=1
  # Quote characters are dropped, not quoted spans, so `git push origin "main"`
  # still resolves to main.
  while IFS= read -r segment; do
    track_cd "$segment"
    # an earlier remote or config edit can change where the push goes: it is then unresolved
    echo "$segment" | grep -qE "${GIT_COMMAND_PREFIX}(config|remote[[:space:]]+(add|set-url|rename|remove|rm))([[:space:]]|$)" && ENV_SHAPE=1
    echo "$segment" | grep -qE "${GIT_COMMAND_PREFIX}push([[:space:]]|$)" || continue
    check_push_segment "$segment"
  done < <(printf '%s\n' "$GIT_TEXT" | tr -d "\"'" | tr ';&|' '\n')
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
# The `at grant` and variable-command checks below read GRANT_SEGS instead: the same text split only outside quotes
# (split_segments), so a `|` inside a quoted pattern starts no segment. The plain split stays for a command whose
# quoted text may run as code (a shell, an interpreter, eval, ssh, watch, ...: CODE_RUNNER), one holding `$(`, a
# backtick, `<(` or `>(` (nested quotes the splitter cannot follow), and one with a quote left open.
GRANT_REFUSED="Only the owner grants a merge, a level or the hub: '! at grant ...' or a typed grant phrase. Ask the owner."
# cut_commit_messages: stdin segments with the `-m`/`--message` text cut from a segment that starts with `git … commit`
cut_commit_messages() {
  sed -E -e "\\%^[[:space:]]*${GIT_COMMAND_PREFIX}commit([[:space:]]|\$)%{" \
    -e 's/(-m|--message)(=|[[:space:]]+)"([^"`$]|\$[^("])*"//g' \
    -e "s/(-m|--message)(=|[[:space:]]+)'[^'\`\$]*'//g" -e '}'
}
CODE_RUNNER='(^|[^A-Za-z0-9_.-])(sh|bash|zsh|dash|ksh|fish|python[0-9.]*|node|perl|ruby|php|eval|exec|script|watch|ssh|su|sudo|parallel|tmux|screen)([[:space:]]|$)'
# a heredoc fed to code (`python3 - <<EOF`, `bash <<EOF`) is a program, not a message: it is read like the command line
GSRC=$NO_HEREDOC
printf '%s\n' "$COMMAND" | grep '<<' | grep -qE "$CODE_RUNNER" && GSRC=$COMMAND
GRANT_TEXT_BT=$(printf '%s\n' "$GSRC" | tr ';&|' '\n' | cut_commit_messages | tr -d "\"'\\\\")
GRANT_TEXT=$(printf '%s\n' "$GRANT_TEXT_BT" | tr '`' ' ')  # a backtick starts a command, like a space
# nested: the command holds `$(`, a backtick, `<(` or `>(`
nested() { [[ "$1" == *'$('* || "$1" == *'`'* || "$1" == *'<('* || "$1" == *'>('* ]]; }
QSPLIT_OK="" QUOTE_OPEN="" GRANT_SEGS="$GRANT_TEXT"
if ! nested "$GSRC"; then
  if ! QSEGS=$(split_segments "$GSRC"); then
    QUOTE_OPEN=1
  elif ! echo "$GRANT_TEXT" | grep -qE "$CODE_RUNNER"; then
    QSPLIT_OK=1
    GRANT_SEGS=$(printf '%s\n' "$QSEGS" | cut_commit_messages | tr -d "\"'\\\\")
  fi
fi
deny_grant() { echo "BLOCKED: '$COMMAND' $1. $GRANT_REFUSED" >&2; exit 2; }
if echo "$GRANT_TEXT" | grep -qE 'agents-template/grants([/[:space:]]|$)'; then
  deny_grant "names the owner-grant store"
fi
# the owner-grant hook script: a payload piped into it records the owner's yes; named by anything but a read-only command
if echo "$GRANT_TEXT_BT" | grep -E 'owner-grant(\.sh|[[:space:]/]|$)' | grep -qE '\$\(|`|\||--pre' \
  || echo "$GRANT_TEXT" | grep -E 'owner-grant(\.sh|[[:space:]/]|$)' \
  | grep -qvE '^[[:space:]]*(git[[:space:]]+(add|diff|log|show|status|blame|restore|ls-files|commit)|cat|head|tail|grep|rg|ls|wc|diff|shellcheck|bash[[:space:]]+-n)[[:space:]]'; then
  deny_grant "names the owner-grant hook script"
fi
# grants.py run as a program, python running it (`-m grants`, runpy, exec) or importing it (`-c "...; import grants"` spans `;`)
if echo "$GRANT_TEXT" | grep -qE '(^|[^A-Za-z0-9_])grants\.py[[:space:]]+(prompt|yes|park|answer)([[:space:]]|$)' \
  || { echo "$GRANT_TEXT" | grep -qE '(^|[[:space:]/])python[0-9.]*([[:space:]]|$)' && echo "$GRANT_TEXT" | grep -qE \
    'import[[:space:]]+([^;]*[[:space:],])?(grants|git_rules|at)([[:space:],;.]|$)|from[[:space:]]+(grants|git_rules)[[:space:]]|(^|[^A-Za-z0-9_])(grants|at)\.(record|set_hub|set_rule|from_prompt|park|yes|answer|main|cmd_grant)|git_rules\.path|import[[:space:]]+lib\.at([[:space:],;.)]|$)|from[[:space:]]+lib\.at[[:space:]]|(__import__|import_module)[[:space:]]*\([[:space:]]*(grants|git_rules|at)|(^|[^A-Za-z0-9_-])-[A-Za-z]*m[[:space:]]*(grants|git_rules|at|runpy)([[:space:].]|$)|(^|[^A-Za-z0-9_])grants\.py|(run_module|run_path|spec_from_file_location|exec)[[:space:]]*\(.*(grants|git_rules)'; }; then
  deny_grant "runs or imports grants.py, git_rules.py or at.py"
fi
# a push as the first word of a bash -c, sh -c or eval string is read by no push check
if echo "$GRANT_TEXT" | grep -qE '((ba|z|da|k)?sh[[:space:]]+-[a-z]*c|eval)[[:space:]]+git[[:space:]]+push([[:space:]]|$)'; then
  deny_push "a push inside bash -c, sh -c or eval is not checked; issue the push as a plain \`git push\` command."
fi
# `codex ... resume` starts a child that keeps the parent's session id, the one id a one-use yes is bound to
if echo "$GRANT_TEXT" | grep -qE '^[[:space:]]*(((timeout[[:space:]]+[0-9.]+[smhd]?|nice([[:space:]]+-n[[:space:]]+-?[0-9]+)?|nohup|time|command|env)|[A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*)[[:space:]]+)*([^[:space:]]*/)?codex([[:space:]]+[^[:space:]]+)*[[:space:]]+resume([[:space:]]|$)'; then
  deny_grant "resumes a Codex session (a resumed child keeps this session's id)"
fi
GRANT_PHRASE='(allow|revoke)[[:space:]]+merge|autonomy[[:space:]]+(strict|decide|full)|decide[[:space:]]+for[[:space:]]+(pack[[:space:]]|profile[[:space:]]|[A-Za-z][A-Za-z0-9]*-[0-9])'
# a claude or codex run anywhere in the command (wrappers: timeout, nohup, bash -c, script -qc) with a grant phrase
if echo "$GRANT_TEXT" | grep -qE '(^|[^A-Za-z0-9_.-])(claude|codex)([^A-Za-z0-9_.-]|$)' \
  && echo "$GRANT_TEXT" | grep -qiE "$GRANT_PHRASE"; then
  deny_grant "hands a grant phrase to a child session"
fi
TEXT_TOOL='^[[:space:]]*([^[:space:]]*/)?(grep|egrep|rg|ag|echo|printf|cat|head|tail|less|wc)([[:space:]]|$)'
RUNS_CODE='(^|[^A-Za-z0-9_.-])(sh|bash|zsh|dash|ksh|python[0-9.]*|node|perl)([[:space:]]|$)'
# A segment whose first word is a text tool (`grep -n 'at grant' f`) only reads the words: skipped when the command was
# split outside quotes (QSPLIT_OK: no code runner, nothing nested). `at grant --help` only prints the usage. A quoted
# `|`, `;`, `&` or `!` stays inside its segment, so it also counts as a word boundary before `at` (`"x|at grant ..."`).
# grant_reads <segment>: the segment is exactly `at grant --help|-h`, or each `at grant` in it is followed by
# show|check|list. A redirect left at the end by the split (`2>&1 | head` reads `2>`) is dropped first.
grant_reads() {
  set -- "$(printf '%s' "$1" | sed -E 's#([[:space:]]+[0-9]*>(/dev/null)?)+[[:space:]]*$##')"
  echo "$1" | grep -qE '^[[:space:]]*([^[:space:]]*/)?at(\.py)?[[:space:]]+grant[[:space:]]+(--help|-h)[[:space:]]*$' && return 0
  ! echo "$1" | grep -oE '(^|[[:space:](|;&!])([^[:space:]]*/)?at(\.py)?[[:space:]]+grant([[:space:]]+[^[:space:]]+)?' \
    | grep -vqE '[[:space:]]grant[[:space:]]+(show|check|list)$'
}
while IFS= read -r segment; do
  # a subagent shares its parent's session and so its yes: at pr merge there never asks (--no-ask), the parent merges
  # it. A text tool that only reads the words (`grep -rn 'at pr merge' docs`) is not a merge.
  if [ -n "$AGENT_ID" ] && ! { [ -n "$QSPLIT_OK" ] && echo "$segment" | grep -qE "$TEXT_TOOL"; } \
    && echo "$segment" | grep -E '(^|[^A-Za-z0-9_.-])at(\.py)?[[:space:]]+pr[[:space:]]+merge([[:space:]]|$)' | sed 's/#.*//' | grep -qv -e '--no-ask'; then
    echo "BLOCKED: '$COMMAND': a subagent runs 'at pr merge' with --no-ask, so an ask rule never uses the parent's yes." >&2
    exit 2
  fi
  if echo "$segment" | grep -qE '(^|[[:space:](|;&!])([^[:space:]]*/)?at(\.py)?[[:space:]]+grant([[:space:]]|$)' \
    && ! grant_reads "$segment" \
    && ! { [ -n "$QSPLIT_OK" ] && echo "$segment" | grep -qE "$TEXT_TOOL"; }; then
    deny_grant "runs at grant"
  fi
  if echo "$segment" | grep -qE '(^|[[:space:](|;&!])xargs([[:space:]]+[^[:space:]]+)*[[:space:]]+([^[:space:]]*/)?at(\.py)?([[:space:]]|$)' \
    && echo "$GRANT_TEXT" | grep -qE '(^|[[:space:]])grant([[:space:]]|$)'; then
    deny_grant "runs at grant through xargs"
  fi
done <<< "$GRANT_SEGS"

# Raw merges: in an armed run or a supervised session (AGENTS_SUPERVISOR), a run merges through `at pr merge`, which
# holds the gates, so these are refused: `gh pr merge`; `gh api` with a merge path (`…/pulls/N/merge`, `…/merges`), a
# merge mutation, a `$(`/backtick that could build one, or a graphql `query=` field holding a `$` or a backtick; a
# `${`/`$name` next to `pr merge` or `/merg`, or as the command word of a segment that holds a merge word (its own
# message); `gh alias set` and `gh auth token` (a renamed merge, or a
# token for curl); and inline python/node/perl code naming `gh … pr … merge` or `/merge`. Built words are refused by
# shape, not by spelling: a `gh pr` whose subcommand word holds a `$` or a backtick, and any `gh api` call with
# method PUT (the REST merge) or a `$`/backtick in its path argument. An unarmed session is
# untouched (the seed `ask` rule on `gh pr merge` still prompts there). Matched on the grant fence's text (quote
# characters dropped, commit message cut). A segment whose first word is a text tool (`grep 'gh pr merge' f`,
# `echo … > notes.md`) only reads the words, unless the command also runs a shell or an interpreter (`echo … | bash`)
# or the segment holds a command or process substitution (`echo $(gh pr merge 1)`, `cat <(gh pr merge 1)`).
# Script files are the accepted same-uid residual.
GH='(^|[^A-Za-z0-9_.-])gh([[:space:]]+(-R|--repo)([[:space:]]+|=)[^[:space:]]+)*[[:space:]]+'
GHPR="${GH}pr([[:space:]]+(-R|--repo)([[:space:]]+|=)[^[:space:]]+)*[[:space:]]+"
INLINE_CODE='(^|[^A-Za-z0-9_.-])(python[0-9.]*|node|perl)([[:space:]]+-[^[:space:]]+)*[[:space:]]+-[A-Za-z]*[ce]'
API_PUT='(^|[[:space:]])(-[A-Za-z]*X[[:space:]=]*|--method([[:space:]]+|=))PUT([^A-Za-z]|$)'
has() { printf '%s\n' "$1" | grep -qE "$2"; }
MERGE_PATH='/merges?([^A-Za-z0-9_.-]|$)'
# api_path_built <segment>: a word after `api` that is neither a flag nor a flag's value holds a `$` or a backtick. The
# path argument is one of those words; with quote characters gone a quoted header can split into more, so every such
# word counts (a false denial, never a pass).
api_path_built() {
  local -a w; local i=0 n
  read -ra w <<< "$1"; n=${#w[@]}
  while [ "$i" -lt "$n" ] && [ "${w[i]}" != api ]; do i=$((i + 1)); done
  for ((i = i + 1; i < n; i++)); do
    case "${w[i]}" in
      -X|-H|-f|-F|-q|-t|-p|--method|--header|--field|--raw-field|--jq|--template|--input|--hostname|--preview|--cache) i=$((i + 1)) ;;
      -*) ;;
      *) [[ "${w[i]}" == *[\$\`]* ]] && return 0 ;;
    esac
  done
  return 1
}
MERGE_HIT=""
has "$GRANT_TEXT" "$RUNS_CODE" && TEXT_SKIP="" || TEXT_SKIP=1
while IFS= read -r segment; do
  [ -n "$TEXT_SKIP" ] && ! nested "$segment" && has "$segment" "$TEXT_TOOL" && continue
  has "$segment" "${GH}(alias[[:space:]]+set|auth[[:space:]]+token)([^A-Za-z0-9_-]|\$)" && MERGE_HIT=1
  has "$segment" "${GHPR}(merge([^A-Za-z0-9_-]|\$)|[^[:space:]]*[\$\`])" && MERGE_HIT=1
  if has "$segment" "${GH}api([[:space:]]|\$)"; then
    # `/merge` anywhere in the command counts next to a `gh api` segment: the path can sit on another line.
    { has "$GRANT_TEXT" '/merges?([^A-Za-z0-9_-]|$)|mergePullRequest|mergeBranch|enablePullRequestAutoMerge' \
      || printf '%s\n' "$segment" | grep -qiE "$API_PUT" || api_path_built "$segment" \
      || [[ "$COMMAND" == *'$('* || "$COMMAND" == *'`'* ]] \
      || has "$segment" '(^|[[:space:]])(-[A-Za-z]*X[[:space:]=]*|--method([[:space:]]+|=))[^[:space:]]*[$`]' \
      || { has "$segment" '(^|[[:space:]])xargs[[:space:]]' && has "$GRANT_TEXT" "$MERGE_PATH|\\\$"; }; } && MERGE_HIT=1
  fi
done < <(printf '%s\n' "$GRANT_TEXT_BT" | tr ';&|' '\n')
# A command built from a shell variable (`g=gh; $g pr merge 1`, `…/merg${x}e`): a `${` or `$name` in a command that
# also holds `pr merge`, `/merg` or `merge` in a `gh api` segment. A bare `gh` with a variable argument
# (`gh pr view "$url"`) is not a hit. The gated `at pr merge <url>` is left out first.
at_pr_merge_word() { sed -E 's#(^|[[:space:](/])at(\.py)?[[:space:]]+pr[[:space:]]+merge([[:space:]]|$)#\1at-pr-merge #g'; }  # its <url> stays an argument
VAR_TEXT=$(printf '%s\n' "$GRANT_TEXT" | at_pr_merge_word)
has "$VAR_TEXT" '\$(\{|[A-Za-z0-9_])' && has "$VAR_TEXT" "pr[[:space:]]+merge|/merg|${GH}api.*merg" && MERGE_HIT=1
# A segment whose command word is a variable (`$g pr merge 1`, `"$GH" api …/merge`) runs a program the text cannot
# name: a hit only when that segment also holds a merge word as a whole word (merge, pr, api, graphql, gh), so
# `"$VIRTUAL_ENV/bin/python" -m pytest` or a path holding `owner-grants-and-merge` passes.
# The merge word may sit in another segment of the same command (`G=gh; A=pr; B=merge; $G $A $B 1`), so the word
# is looked for in the whole command; a command word whose variable a segment of the command assigns at its start
# (`a=g; b=h; $a$b …`) is a hit whatever the words.
# A `/` joins a word to its path (`"$VENV/bin/python" -m pytest tests/app/api/` holds no `api` word), and segments are
# split outside quotes (GRANT_SEGS: `grep -E "pr|$PAT" f` holds no `$PAT` segment). A command whose quotes cannot be
# split (one left open) is a hit when it holds a variable and a merge word.
VAR_CMD_HIT=""
MERGE_WORD_ANY=""
has "$VAR_TEXT" '(^|[^A-Za-z0-9_./-])(merge|pr|api|graphql|gh)([^A-Za-z0-9_./-]|$)' && MERGE_WORD_ANY=1
VAR_SEGS=$(printf '%s\n' "$GRANT_SEGS" | tr '`' ' ' | at_pr_merge_word)
if [ -n "$QUOTE_OPEN" ] && [ -n "$MERGE_WORD_ANY" ] && has "$VAR_TEXT" '\$(\{|[A-Za-z0-9_])'; then
  VAR_CMD_HIT=1
fi
while IFS= read -r segment; do
  has "$segment" '^[[:space:]({]*\$(\{|[A-Za-z0-9_])' || continue
  [ -n "$MERGE_WORD_ANY" ] && VAR_CMD_HIT=1
  cmd_var=$(printf '%s\n' "$segment" | sed -nE 's/^[[:space:]({]*\$\{?([A-Za-z_][A-Za-z0-9_]*).*/\1/p')
  [ -n "$cmd_var" ] && has "$VAR_SEGS" "^[[:space:]({]*(export[[:space:]]+|local[[:space:]]+|readonly[[:space:]]+|declare[[:space:]]+[^[:space:]]*[[:space:]]*)?([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*${cmd_var}=" \
    && VAR_CMD_HIT=1
done <<< "$VAR_SEGS"
# `gh api graphql` with a `query=` field built by the shell (a `$` or backtick in its value, or in the field's key):
# the mutation's name could come from a variable. Fields are read from the command with its quoting (python3 shlex);
# text shlex cannot split counts as built.
if has "$GRANT_TEXT" "${GH}api([[:space:]]|\$)" && has "$GRANT_TEXT" 'graphql'; then
  python3 -I - "$NO_HEREDOC" <<'PY' 2>/dev/null || MERGE_HIT=1
import shlex, sys
try:
    lex = shlex.shlex(sys.argv[1], posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    words = list(lex)
except ValueError:
    sys.exit(1)
for i, w in enumerate(words):
    field = None
    if w in ("-f", "-F", "--field", "--raw-field") and i + 1 < len(words):
        field = words[i + 1]
    elif w.startswith(("--field=", "--raw-field=")):
        field = w.split("=", 1)[1]
    elif w[:2] in ("-f", "-F") and len(w) > 2:
        field = w[2:]
    if field is None:
        continue
    k, _, v = field.partition("=")
    if any(c in k for c in "$`") or (k == "query" and any(c in v for c in "$`")):
        sys.exit(1)
PY
fi
has "$GRANT_TEXT" "$INLINE_CODE" && has "$GRANT_TEXT" 'gh[^A-Za-z0-9]+pr[^A-Za-z0-9]+merge|/merge' && MERGE_HIT=1
if { [ -n "$MERGE_HIT" ] || [ -n "$VAR_CMD_HIT" ]; } && { [ -n "${AGENTS_SUPERVISOR:-}" ] || run_armed; }; then
  [ -n "$MERGE_HIT" ] || echo "BLOCKED: '$COMMAND': a command run from a variable next to a merge word (merge, pr, api, graphql, gh). Name the program literally; a run merges a PR only through 'at pr merge <PR-URL> --task <ID>'." >&2
  [ -z "$MERGE_HIT" ] || echo "BLOCKED: '$COMMAND': a run merges a PR only through 'at pr merge <PR-URL> --task <ID>' (hub PRs merge; a code PR needs the owner's merge grant, green CI, a review stamp and a passed verify, else it waits as 'Merge pending:' and the work stacks on it)." >&2
  exit 2
fi

# The stack lease trusts origin/HEAD (the default branch) and agents.protectedBranches, so an armed run may not change
# them: `git remote set-head` other than exactly `git remote set-head <name> --auto|-a` (which asks the remote; any
# other or extra argument, such as `--auto --no-auto <b>`, is refused), and any `git config` write to the key
# (any scope; git keys are case-insensitive), a remove/rename of the `agents` section, or `--edit`. A read
# (`git config [--scope] [--get|get] agents.protectedBranches`) stays allowed. Direct edits of .git files are the
# accepted same-uid residual.
TRUST_HIT=""
while IFS= read -r segment; do
  if has "$segment" "${GIT_COMMAND_PREFIX}remote[[:space:]]+set-head([[:space:]]|\$)" \
    && ! has "$segment" "^[[:space:]]*${GIT_COMMAND_PREFIX}remote[[:space:]]+set-head[[:space:]]+[A-Za-z0-9._][A-Za-z0-9._-]*[[:space:]]+(--auto|-a)[[:space:]]*\$"; then
    TRUST_HIT="git remote set-head other than exactly 'git remote set-head <name> --auto'"
  fi
  has "$segment" "${GIT_COMMAND_PREFIX}config([[:space:]]|\$)" || continue
  if printf '%s\n' "$segment" | grep -qiE '(^|[[:space:]])(--)?(remove|rename)-section([[:space:]]+|=)agents([[:space:]]|$)|(^|[[:space:]])(--edit|-e|edit)([[:space:]]|$)' \
    || { printf '%s\n' "$segment" | grep -qiE 'agents\.protectedbranches' && ! printf '%s\n' "$segment" | grep -qiE \
      "${GIT_COMMAND_PREFIX}config([[:space:]]+(--local|--global|--system|--worktree|--show-origin|--show-scope|--type=[a-z-]+|--bool))*[[:space:]]+((--get|--get-all|get)[[:space:]]+)?agents\\.protectedbranches[[:space:]]*\$"; }; then
    TRUST_HIT="a git config write to agents.protectedBranches"
  fi
done < <(printf '%s\n' "$GRANT_TEXT" | tr ';&|' '\n')
# the lease reads the remote-tracking ref and its reflog: an armed run writes neither by hand
if has "$GRANT_TEXT" "${GIT_COMMAND_PREFIX}update-ref[^;&|]*(refs/remotes/|--stdin)" \
  || has "$GRANT_TEXT" '(>|(^|[^A-Za-z0-9_-])(tee|cp|mv)[[:space:]])[^;&|]*(\.git/logs|logs/refs/remotes)'; then
  TRUST_HIT="a hand write to a remote-tracking ref or a reflog"
fi
if [ -n "$TRUST_HIT" ] && run_armed; then
  echo "BLOCKED: '$COMMAND': $TRUST_HIT in an armed run; the force-push lease trusts the default branch and the protected list. Ask the owner." >&2
  exit 2
fi

# scratch_only: the whole command is `[cd <path> && ]git [-C <path>] reset|clean …[ && git apply|status|log|diff …]*`,
# every word literal, and that repository's working tree and common git directory are both under the temp directory (a
# linked worktree of a real repository is not).
scratch_only() {
  local w='[A-Za-z0-9_./:=@,+~^%-]+' p='/[A-Za-z0-9_./@,+-]*' ref='[A-Za-z0-9_.][A-Za-z0-9_./~^-]*' re d real root flag
  re="^(cd ($p) && )?git( -C ($p))? (reset( (-q|--quiet|--hard|$ref))+|clean( (-[fdxXqn]+|--force))+)( && git (apply|status|log|diff)( $w)*)*\$"
  [[ "$TRIMMED" =~ $re ]] || return 1
  d=${BASH_REMATCH[4]:-${BASH_REMATCH[2]:-$CWD}}
  [[ "${BASH_REMATCH[2]}/${BASH_REMATCH[4]}/" != */../* && -d "$d" ]] || return 1
  [ -z "${BASH_REMATCH[2]}" ] || [ -d "${BASH_REMATCH[2]}" ] || return 1
  for flag in --show-toplevel --git-common-dir; do
    real=$(cd -P "$d" 2>/dev/null && cd -P "$(git rev-parse "$flag" 2>/dev/null)" 2>/dev/null && pwd -P) || return 1
    for root in /tmp /var/tmp "${TMPDIR:-/tmp}"; do
      root=$(cd -P "$root" 2>/dev/null && pwd -P) || continue
      [[ "$root" != / && "${HOME}/" != "$root/"* && "$real" == "$root/"* ]] && continue 2
    done
    return 1
  done
}

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  if echo "$STRIPPED_COMMAND" | grep -qE "$pattern"; then
    case "$pattern" in *'reset[['*|*'clean[['*) scratch_only && continue ;; esac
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
