## Test plan

| Behaviour (findings-3 item) | Lowest layer | Tests |
|---|---|---|
| 1. The lease exception accepts only `--force-with-lease=refs/heads/<b>:<sha> origin <b>:refs/heads/<b>`, with the same `<b>` all three times | hook unit (test-hooks.sh) | `stack lease: the pinned form passes…`, `…the unpinned form is denied`, `…a pinned form with a mismatched destination is denied`; the existing lease cases now use the pinned form |
| 1. `plain_branch` refuses `tags/`, `notes/` and a first part that names a configured remote (hook) | hook unit | `stack lease: tags/<tag> is denied`, `…a branch named after a remote (upstream/x) is denied` |
| 1. The same refusals in `at pr stack`, which now pushes the pinned form | CLI (test-at.sh, real bare remote) | `pr stack: refuses the ref path or symbolic name tags/v1` (and `notes/x`), `pr stack: refuses a branch whose first part is a remote name`; the existing `pr stack --push: … pushed with lease` / `origin has the rebased branch` now runs the pinned form end to end |
| 1. Real-remote proof | probe | the probe output is below |
| 2. `gh pr` with `$` or a backtick in the subcommand word, `gh api` with PUT, `gh api` with `$` or a backtick in the path | hook unit | `merge fence: armed run denies a built word: …`, 14 forms |
| 2. Ordinary forms stay allowed | hook unit | `merge fence: stays allowed in an armed run: …` (GET api, `-X GET`, graphql `-f id=$ID`, `gh pr create … --body` with backticks), plus the existing `gh pr view "$url"`, `gh pr create --base "$b"`, `gh run view $id` |
| 3. `remote set-head` other than `--auto`/`-a`, and a `git config` write to `agents.protectedBranches`, are denied in an armed run | hook unit | `trust inputs: armed run denies: …`, 9 forms; `…stays allowed…`, 6 forms; `…an unarmed session may set them` |

There are no new fixtures. The hook test adds one `Stack:` line pair (`tags/v1`, `upstream/x`) and one `remote add upstream` to the existing lease fixture.

## What changed

**Item 1, structural.**
- The hook's exception regex (`block-dangerous-git.sh` `check_push_segment`) now accepts only the pinned shape and requires `BASH_REMATCH[1] == [3] == [4]`.
- `plain_branch` adds `tags/*` and `notes/*`, and refuses `<first>/…` when `<first>` is a remote of the checkout (`git -C "$dir" remote`).
- `pr_merge.py`: `plain_branch(b, c=None)` gets the same prefixes and the same remote check. `cmd_stack` repeats the check once the checkout is known. `--push` builds one `refspec` list and uses it for both the hook payload and the real `git push`, so the two cannot drift apart.

**Item 2, refused by shape, not by spelling.**
- A new `GHPR` pattern also allows `-R/--repo` between `pr` and the subcommand.
- A hit is `gh pr merge`, or a `gh pr` whose subcommand word contains `$` or a backtick.
- A `gh api` call is a hit when it uses method PUT (`-X PUT`, `-XPUT`, `-X=PUT`, `--method PUT|=PUT`, any case), or when `api_path_built` finds a `$` or backtick in any word that is neither a flag nor a flag's value.
- The loop now reads `GRANT_TEXT_BT`, the grant-fence text before backticks become spaces. `GRANT_TEXT` is derived from it, so its behaviour is unchanged.

**Item 3.** A new block after the merge fence. In an armed run it denies:
- `git remote set-head` without `--auto`/`-a`;
- any `git config` segment that names `agents.protectedBranches` (case-insensitive), unless it is exactly `config [scope flags] [--get|--get-all|get] agents.protectedBranches`;
- `--remove-section`/`--rename-section agents` and `--edit`.

I matched an exact read shape instead of looking for a read word anywhere, because `git config set agents.protectedBranches get` would otherwise pass. That case is tested.

## Checks run
- `bash plugins/agents-core/hooks/tests/test-hooks.sh`: `Summary: 571 passed, 0 failed.`
- `bash scripts/tests/test-at.sh`: `test-at: 556 passed, 0 failed` (rc=0).
- `bash -n` on the hook: OK. `py_compile pr_merge.py`: OK. Shellcheck printed nothing; I did not confirm it is installed.
- Probe 1: the original rr2-probe.sh, rerun as is. Every unpinned lease is rc=2, including `tags/v1`; `origin v1` is unchanged (`= base`). The gh forms `$x`, `"$x"`, `m${x}erge` and the `$m`/`$p` PUT forms are rc=2; the ordinary forms are rc=0; `set-head origin work` and `config agents.protectedBranches none` are rc=2.
- Probe 2: a new `rr3-probe.sh` against a real bare remote. Real output, excerpt:
```
== pinned form
rc=2 git push --force-with-lease=refs/heads/tags/v1:5c3a… origin tags/v1:refs/heads/tags/v1
rc=0 git push --force-with-lease=refs/heads/Main:5c3a… origin Main:refs/heads/Main
   5c3aee3..f652a56  Main -> Main
rc=0 git push --force-with-lease=refs/heads/MAIN:5c3a… origin MAIN:refs/heads/MAIN
error: failed to push some refs to '/tmp/rr3.HuKF/origin.git'
rc=2 … main. / main/ / main.lock / .main
rc=0 git push --force-with-lease=refs/heads/next:5c3a… origin next:refs/heads/next
   5c3aee3..f652a56  next -> next
origin v1: 5c3aee32… base=5c3aee32…
origin next: f652a561… local next=f652a561…
rc=0 gh api repos/o/r/pulls/1
rc=0 git remote set-head origin --auto
rc=0 git config --get agents.protectedBranches
```
The pinned push of the `Stack:` branch `next` reaches the real remote. The tag is never rewritten.

## Concerns for the reviewer
- **One fix outside the rulings.** The text-tool skip in the merge fence let `echo $(gh pr merge 1)` and ``echo `gh pr merge 1` `` through: the segment starts with `echo`, so it was skipped, but the substitution still runs. The skip no longer applies when the segment holds `$(` or a backtick. It is one condition, and it is tested (`echo $(gh pr merge 1)`). Revert it if you want the round held strictly to the rulings.
- **`Main` and `MAIN` pass the hook.** Each is a distinct branch named in a `Stack:` line, and the probe shows they are separate on a case-sensitive remote. On a case-insensitive remote (a bare repo with loose refs on macOS/APFS), `Main` could alias `main`, because `is_protected` and the origin/HEAD comparison match case exactly. I did not change this.
- **Residuals I left alone (same-uid, not in the rulings).** The agent can still change the trust inputs without the two denied commands:
  - `git symbolic-ref`/`update-ref refs/remotes/origin/HEAD …`
  - `git config include.path <file>`
  - editing `.git/config` directly

  Item 3's ruling named only `set-head` and the config key.
- **False denials I accepted.**
  - A graphql `query=` containing `$var` with spaces can split into a positional word holding `$`, so the call is denied.
  - `gh api` with a variable in the path (GET included) is denied in an armed run, as the ruling asks.
  - The bare read `git config agents.protectedBranches` is allowed; `git config -f <file> --get agents.protectedBranches` is denied.

## Status: DONE_WITH_CONCERNS
## Summary: All three findings-3 items are fixed. The lease push and the hook now use one pinned `refs/heads/<b>` shape, and `tags/`, `notes/` and remote-name prefixes are refused in both places. Built `gh pr`/`gh api` words and PUT are denied by shape. `set-head` and writes to the protected-branch key are denied in an armed run. Both test suites are green and the real-remote probes were rerun.
## Concerns: one fix outside the rulings (text-tool skip with command substitution); case-insensitive remote aliasing of `Main`; agent-writable trust inputs other than the two denied commands remain
## Files changed: /home/vi/work/repos/project_template/plugins/agents-core/hooks/block-dangerous-git.sh, /home/vi/work/repos/project_template/plugins/agents-core/lib/pr_merge.py, /home/vi/work/repos/project_template/plugins/agents-core/hooks/tests/test-hooks.sh, /home/vi/work/repos/project_template/scripts/tests/test-at.sh
## Not checked: full `scripts/tests/run-all.sh` (left for before the commit, per the scoped-checks rule); shellcheck may not be installed; `gh` behaviour with a lowercase `--method put` (treated as PUT, so it fails closed); probe script at /tmp/claude-1000/-home-vi-work-repos-project-template/dcf05d1c-289b-4ce0-b945-f81919666133/scratchpad/rr3-probe.sh

Report: docs/_plans/_runs/owner-grants-and-merge/phase-2/report-fix-3.md