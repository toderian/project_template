## Status: DONE_WITH_CONCERNS
Report: docs/_plans/_runs/push-policy/critique-2.md

## Verdict: REVISE

I used `DONE_WITH_CONCERNS` instead of the `DONE` the brief asked for. My role definition maps REVISE to that status, and the scores below give REVISE.

### Scores
| Axis | Score | Delta | Evidence |
|---|---|---|---|
| Assumption audit | 2 | — | Most citations check out: `:276-292`, `grants.py:244-247`, `:48-50`, `block-write-sensitive.sh:25,57-60`. But "key by the real destination" is not complete: there are 5 resolution gaps (B3). The plan also contradicts itself on missing identity, `:100` vs `:106/:212/:255` (B6). |
| Scope creep | 4 | +1 | The harness prompt is cut, there is no `release` key and no `at policy`. The Out list is explicit. |
| Existing solutions | 3 | — | The codebase search is good. It misses `@{push}` and the existing `plain_branch` (`block-dangerous-git.sh:205-209`), which close B3c and B3e. Nothing outside the codebase was searched. |
| Minimalism | 3 | +1 | Every phase has a Shape. P4 is net negative. One new lib file, and it is justified. The hook's +45 budget is tight once B3 is fixed; expect about +60. |
| Uncertainty | 2 | — | The P1 fallback (plan `:203`) opens a hole (B1). A nested resume of the live session is not covered (B2). The 1.28.0 push route depends on an unchecked marketplace source (B8). |
| **Composite** | **2.8** | **+0.4** | |

### Round-1 resolutions
- **F2:** partly closed (B5).
- **F4:** closed. `pr_merge.py:327-330` is the right seam. `deny` beats a grant, and supervisor grants are kept.
- **F5:** closed. The hook skips the tag refspec at `:347`, and `refs/heads/master` is stripped at `:348` before `require_confirmed`. The plan cites `:299` for `--atomic`, but `--atomic` is actually handled by `--*) ;;` at `:305`.
- **F6:** partly closed (B1, B2).
- **F9:** open for the pending store and one-use grants (B4).
- **F1:** partly closed (B3).
- **Hub:** an agent cannot mark a hub (`at grant hub` is refused by `grant_reads` `:450-465`, the store path by `:429`, `set_hub` by `:435`). Its `allow` fails on several destination shapes (B3a-d) and on deletes (B5).

### Issues found (blocking, by severity)

**B1 (High): the P1 fallback hands the yes to any session.** Plan `:203` says: "bind the pending entry to repo, action and target instead." With no session binding, an agent can run `codex exec "yes"` in the repo:
- Codex headless runs `owner-grant.sh` (`hooks.codex.json:91-96`).
- The no-owner test (plan `:166-168`) has no signal for a plain `codex exec`.
- The child-session fence matches only `GRANT_PHRASE` (`block-dangerous-git.sh:438-443`).

That records the grant. **Fix:** if a subagent's session id differs, `ask` acts as `deny` in that subagent (PARKED; the parent pushes). Never drop the session binding.

**B2 (High): a nested resume of the live session can type the yes.** Two forms: `codex exec resume <current id> yes`, or `script -qc "claude --resume $CLAUDE_CODE_SESSION_ID yes"` (an interactive entrypoint, so `from_prompt`'s sdk test at `grants.py:254` does not fire). Either one sends a UserPromptSubmit carrying the same `session_id`. Plain-yes words cannot be fenced as text the way `:440` fences grant phrases. A background `sleep N; …` also gets around any check that runs only while a pending entry exists. **Smallest fix:**
1. The PreToolUse hook records the harness PID in the pending entry: the nearest `claude`/`codex` ancestor, from `ps -o ppid=,comm=`.
2. `owner-grant.sh` accepts the yes only from that same ancestor.
3. P1 adds two checks: both hooks see the same ancestor, and a resumed child does not.

A weaker option: in the Bash hook, deny `claude`/`codex` runs that carry `--resume`/`-r`/`--continue`/`-c`/`resume`/`--last`. Add one test either way.

**B3 (High): F1 is not closed.** Each gap lets a hub or `allow` reading send a push somewhere else:
- **a.** `git remote get-url --push` prints only the first `pushurl`, but git pushes to every one. An agent can run `git config --add remote.origin.pushurl <code-url>`; only `agents.protectedBranches` is fenced (`:588-593`), and only in an armed run. **Fix:** use `--all` and apply the strictest result.
- **b.** `cd "$X"; git push origin main`: `track_cd` clears `PUSH_DIR_KNOWN` (`:374`), but the explicit-refspec path never checks it (`:336-349`), so `get-url` would run in the stale `dir`. **Fix:** when `PUSH_DIR_KNOWN` is empty and the destination is a remote name, read `"*"`.
- **c.** A push with no remote named (`:318-333`): git picks `branch.<b>.pushRemote` or `remote.pushDefault`, but the plan names no remote to resolve. **Fix:** resolve it from `git rev-parse --symbolic-full-name @{push}`, or read `"*"`. Never assume origin.
- **d.** `export GIT_DIR=…; git push origin main`: the shape check looks only at the push segment. **Fix:** any `GIT_[A-Z_]*=` or `export`/`declare -x` anywhere in the command reads `"*"`.
- **e.** This one already exists today. `git push origin HEAD:heads/main` reaches `refs/heads/main` through git's DWIM rules (`refs/%s`), but the hook strips only `refs/heads/` (`:348`), so the target reads as `heads/main` and gets `*: allow`. **Fix:** reuse `plain_branch` (`:205-209`). A destination that is not plain, after stripping `refs/heads/`, reads `deny` ("name the branch").

Add one test for each.

**B4 (Medium): F9 is incomplete. The new writers may sit outside the fences.**
- Plan `:148` says "`git-rules` store `pending/<session>.json`" but does not place it under `grants/`.
- The location of the one-use grant is never stated.
- Plan `:217` puts the pending store and the yes in "`git_rules.py`/`grants.py`". The script and import fence (`:433-436`) does not match `git_rules`: `import git_rules` has no `grants` token, and `git_rules.py` does not match `grants\.py`.

**Fix:**
- Put both under `store_root()/git-rules/`, where `:429` and `block-write-sensitive.sh:25` already cover them.
- Keep the pending-to-grant writer only in `grants.py` (`from_prompt --session`).
- The `git_rules.py` CLI exposes `check` only.
- Add `git_rules` to both regexes at `:433-435`.

**B5 (Medium): F2 delete rule.** `refs/remotes/<remote>/HEAD` does not exist for a URL-argument push (there is no remote name) or for a remote added with `git remote add`. In those cases a hub `allow` would pass `git push <hub-url> :main`. **Fix:**
- When the default branch cannot be resolved, every delete on that destination reads `deny`.
- "Names exactly" covers the repo entry, the `"*"` entry and the built-in default.

**B6 (Medium, execution): self-contradiction on missing identity.** Plan `:100` says "a missing identity reads `deny` everywhere". Plan `:106`, `:212` and `:255` say it reads `"*"`. The existing feature-push cases push to `origin` without any `remote add` (`test-hooks.sh:116-136`, which has no `remote add origin`) and expect exit 0. **Fix:** delete "or a missing identity" from `:100`.

**B7 (Medium, execution): hook tests would read the owner's real store.** The push section of `test-hooks.sh` sets no `XDG_STATE_HOME`; it appears only from `:1521` on. So the 1.28.0 hook would read the owner's real `git-rules.json` and `hub.json`, and `ask` cases would write pending files into the real store. **Fix:** in P3, run the push section with a temporary `XDG_STATE_HOME`.

**B8 (Medium): the 1.28.0 push route.** Option B (`at update` before the push) refreshes from the marketplace (`at.py:1325-1333`, `:1435`). If that source is git, it installs 1.27.1 again, and the old gate still refuses the push. **Fix:** make the owner's `! git push --atomic origin refs/heads/master:refs/heads/master refs/tags/v1.28.0:refs/tags/v1.28.0` the stated route; the `!` prefix skips the hook (`:391`). Keep option B only if both of these show a local source:
- `claude plugin marketplace list` lists `agents-template` with a directory source.
- `codex plugin marketplace list --json | jq '.marketplaces[]|select(.name=="agents-template")|.marketplaceSource.sourceType'` prints `"local"`.

### Required changes (REVISE)
Apply B1 to B8 as stated. This was the last allowed round, so the author applies them without another critique.

### Non-blocking
- Step 4 passes only messages that are a bare yes, but step 5's "any other owner prompt deletes it" needs every prompt to reach python while a pending file exists. Make step 4 say so.
- Give the one-use grant the same 10-minute expiry. Consume it only after `project_push_review`/`require_review` pass, so a later refusal does not burn it.
- Yes words: `ok`, `okay`, `go` and `sure` are also how the owner acknowledges a status report. Consider dropping them. This is an owner call.
- `pr_merge.py` takes the session from the environment, which the agent controls (`CLAUDE_CODE_SESSION_ID=<other>`). It could target another session's pending entry. Record this as a same-uid residual in the Security note.
- In P1, also check that `CLAUDE_CODE_SESSION_ID`/`CODEX_SESSION_ID` equals the UserPromptSubmit `session_id`. The merge path depends on it.
- An empty `SID` (`:9` strips it) should make `ask` act as `deny`. Say so.
- P4: remove `[Rr][Ee][Ll][Ee][Aa][Ss][Ee]` from the `owner-grant.sh:22` prefilter.
- The plan cites `:299` for `--atomic`; the correct line is `:305`.