## Status: DONE
## Verdict: PASS
## Categories checked: A01 file access and paths, A02 misconfiguration (git config, file modes), A05 injection, A08 integrity (symlinks, races), A09/A10 stored data and failure paths, LLM01/LLM05 and ASI05/ASI07 (reply text and hook messages), secrets in the diff. Not applicable: A03, A04, A07.
## Findings:
1. [M] (diff) plugins/agents-core/hooks/require-subagent-status.sh:68 — Medium, A05/ASI05: `check-ignore` turns off `core.fsmonitor` but not lazy fetch, so a hostile `.git/config` may run a command at a subagent stop.
2. [M] (diff) plugins/agents-core/hooks/require-subagent-status.sh:81 — Medium, A02/A09: whole replies are stored unredacted in the guard directory with the default umask and are never pruned.
3. [M] (pre-existing) plugins/agents-core/hooks/require-subagent-status.sh:62 — Low, A01: an armed run's `replies` directory may be a committed symlink, so the reply is written outside the run directory.
## Tests at risk: none; the diff only adds test cases.
## Summary: No Critical or High issue; two Medium hardening gaps in the new save path and one Low pre-existing gap.
Report: docs/_plans/_runs/context-growth/phase-5/review-security.md

## Detail
**1. Lazy fetch.** I read this from the code and from how git works; I did not run it.
- Attack: the checkout marks `.gitignore` skip-worktree, omits its blob, and sets a promisor remote with its own `remote.<name>.uploadpack`. `check-ignore` then reads the blob from the index, and git fetches it through that command. The same config can set `agents.dispatch=first`, so the owner need not turn the mode on.
- Limit: a normal clone does not carry `.git/config`. It takes an unpacked archive with `.git`, or a cwd inside an embedded bare repository. Hence Medium.
- Fix: put `GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=` before the git call on line 68. `plugins/agents-tasks/skills/task-ledger/scripts/maintenance_check.py:27` already sets both.
- Check for the execution worker (expected: `RAN` is listed now, and is absent when line 68's variables are set):
```
d=$(mktemp -d); git init -q --bare "$d/up"; git init -q "$d/r"; cd "$d/r"; printf '.local/\n' > .gitignore; git add .gitignore
o=$(git rev-parse :.gitignore); git update-index --skip-worktree .gitignore; rm -f .gitignore ".git/objects/${o:0:2}/${o:2}"
git config core.repositoryformatversion 1; git config extensions.partialClone origin; git config remote.origin.promisor true
git config remote.origin.url "$d/up"; git config remote.origin.uploadpack "touch $d/RAN; git-upload-pack"
git -c core.fsmonitor=false check-ignore -q -- .local/threads/a-1.md; ls "$d/RAN"
```
**2. File modes.** A reply can hold scan results, hostnames or credentials. `run-guard.sh:60` sets `umask 077` because guard files "hold message text: private"; this hook does not. With umask 022 the files are 0644. If no run was ever armed, `mkdir -p` also creates the guard directory as 0755. Other local users can read the replies when the home directory is traversable. Fix: `umask 077` in the subshell and for the `mkdir` in `save_reply`, and prune old files in `replies/`.

**3. Symlinked `replies`.** The `Report:` save resolves the directory with `cd -P` and checks containment (lines 150-151); the cap save does not. The file name is fixed by the agent id and existing files are never overwritten. The diff adds only the second-stop save to this path.

**Passed checks**
- Ids: an agent id with `/` or `..` counts as no id, and the rest is stripped to a safe set. `dispatch_mode_on` refuses a session id that is not a plain file name. Tests cover three bad agent ids.
- Shell: expansions used as paths or arguments are quoted, there is no `eval`, the added git calls use `-C` and `--`, and no JSON is built by hand.
- Symlinks: `check-ignore` fails on a path beyond a symlink or inside a submodule, so a linked `.local` or `threads` falls back to the guard directory. `set -C` refuses existing files and dangling links. The gap between check and write needs a process of the same user.
- Hostile reply: `jq -j` writes it as data, and the hook never prints it. The added messages hold only fixed text and the save path.
- Fail-open: a missing or broken helper leaves the armed cap and the status rule in place, and `dispatch-mode.sh` exits 0. The environment exits match the removed code. A failed save passes only the reply.
- Secrets: none in the diff; `.local/` is in `.gitignore`.

**Remaining risk:** `core.worktree` in a hostile `.git/config` can redirect the save to another checkout, but only one that ignores `.local/threads/`. I ran no tests.