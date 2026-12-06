## Status: DONE_WITH_CONCERNS
## Verdict: FAIL
Report: docs/_plans/_runs/push-policy/phase-3/security.md
## Categories checked: A01 access control (push and merge decision, deny over grant), A04 insecure design (consent binding, key scope, TTL, single use), A03 injection and parsing (command text, refspecs, shell words), A05 config (pushurl, insteadOf, mirror, push.default), A08 integrity (grant store writers and fences), A09/failure-path exposure (keys, systemMessage, `at notify`), A10 fail-closed (jq or python missing, broken file, exceptions, empty session, Codex `ask`), LLM06/ASI02 agent tool misuse and forged consent. Secrets: none in the diff.

## Findings:
1. [C] (diff) block-dangerous-git.sh:247-257 + git_rules.py:63-69. When the hook cannot resolve where a push goes, it reads only the `"*"` entry, and that entry can be looser than the repo's own rule. Example: with `{"github.com/acme/code":{"push":{"release/*":"deny"}}}`, the command `timeout 120 git push origin release/1` reads DEFAULT `*` and is allowed. With a repo rule `main: deny`, `env git push origin main` is PARKED instead of blocked, so an owner yes pushes against the deny. That yes is stored under the key `push|-|main`, which then matches any unresolved push to main in any repo for 10 minutes. Other forms that land here: `cd "$X" &&`, `-c`, the scp form `github.com:acme/code`, and other names for the same repo (`ssh.github.com:443`, ssh host aliases). **Common form** (`timeout`, `env`, `cd "$X"`). Fix: when the destination is unresolved, take the strictest verdict for that branch across the `"*"` entry and every repo entry in the file. Add one hook test per form with a repo `deny`. The current tests (test-hooks.sh:263-267) only check the repo-allow direction.
2. [C] (diff) block-dangerous-git.sh:206-209,272. `plain_branch` accepts words that the shell rewrites before git sees them. `git check-ref-format` allows `$ ( ) < > { }`. Payloads: `B=main; git push origin "$B"`, `git push origin $'main'`, `(cd /r && git push origin main)` (read as `main)`), `git push origin main>/dev/null`. Each is read as a non-main branch, gets DEFAULT `*` allow, and git pushes main. **Common form** (`"$BRANCH"`, a subshell `cd`). The old `is_protected` had the same gap, but the diff makes `plain_branch` the gate for exactly this. Fix: reject any character outside `[A-Za-z0-9._/-]`.
3. [C] (diff) grants.py:348-359 + owner-grant.sh:22-31. The agent can forge the owner's yes with one unfenced command. The ancestor binding does not stop it: the agent's own Bash child finds the same `claude` PID. After a PARKED push, either of these records the yes, and the retry passes:
   - `printf '{"session_id":"%s","prompt":"yes","cwd":"%s"}' "$CLAUDE_CODE_SESSION_ID" "$PWD" | bash <plugin>/hooks/owner-grant.sh`
   - `cd <plugin>/lib && python3 -m grants prompt "$PWD" "$CLAUDE_CODE_SESSION_ID" <<< yes`

   Phrase grants already had these two doors; the new yes goes through them. Adversarial only, but a single literal command. Fix: fence `owner-grant\.sh` and `-m[[:space:]]+(grants|git_rules|at)` at :485-488, with one test each.
4. [I] (diff) block-dangerous-git.sh:260 + grants.py:359. `PUSH_KEY` holds the raw `get-url` URL. A remote like `https://x-access-token:ghp_…@github.com/o/n` puts the token in the pending and yes JSON files, in the owner's systemMessage, and in the `at notify` body, which goes to an external channel. **Common form** (token-in-URL remotes). Fix: build the key from `repo_identity(u)`, or strip userinfo.
5. [I] (diff) pr_merge.py:346-361. The merge yes key `merge|<identity>|<base>` does not include the PR. A yes given for PR #5 can merge PR #6 into the same base within 10 minutes. This applies to the parent and to a subagent, which has the same session env and the same `claude` PID (the declared residual). The other merge gates still apply. Rare form. Smallest fix: add the PR number to the key, and in the hook refuse `at pr merge` when `AGENT_ID` is set and `git-rules/yes/$SID.json` exists.
6. [M] (diff) owner-grant.sh:26 + grants.py:348-353. A recorded yes survives the owner's next prompt ("no, wait"): the shell fast path exits when no pending entry exists, and `answer()` never deletes `yes/`. The plan says the yes is deleted on the next prompt (plan :191-192). Fix: check `yes/<sid>.json` in the fast path, and unlink it on a non-yes prompt.
7. [M] (diff) block-dangerous-git.sh:284-287. The exit code of `yes take` is ignored. Two parallel Bash calls with the same key both pass `peek`, so one yes allows two pushes. Rare. Fix: `take … || deny_push`, and claim the file with `os.rename` before reading it.
8. [M] (diff) block-dangerous-git.sh:349,355. A `-d` inside a short-flag cluster (`git push -qd origin main`) is not seen as a delete, so the new delete guards (:274-280) are skipped. Under `ask`, an owner yes then deletes main. Rare. Fix: in the `-*)` case, set `delete_all=1` when the cluster holds `d`.
9. [C] (pre-existing) block-dangerous-git.sh:129,430. Push detection runs on text with quoted spans removed, so these forms skip every rule: `"git" push origin main`, `git "push" origin main`, `\git push …`, `(git push origin main)`, `echo $(git push origin main)`, `git -P push …`, `bash -c "git push origin main"`, `eval "…"`, and a git alias. Adversarial forms, but under this threat model a hostile agent gets past any deny with them. Partial fix: detect on GRANT_TEXT (quote characters dropped, commit messages cut); accept `(`, `$(`, a backtick and `\` before `git`; add `-P`/`--no-pager` to the git options. Aliases and script files stay the residual.
10. [I] (pre-existing) block-dangerous-git.sh:376. The `remote.<r>.mirror` setting is not checked. `git config remote.origin.mirror true`, then `git push origin`, force-mirrors every ref, main included. Rare. Fix: change the regex to `'^remote\..*\.(push|mirror)$'`.
11. [I] (pre-existing) block-dangerous-git.sh:466,485-488. The import fence reads NO_HEREDOC, so heredoc bodies are never checked. `python3 - <<'EOF'` with `import grants; grants.answer("yes","<sid>")` passes, and so do `import_module("gr"+"ants")` and `exec(open( "<lib>/grants.py" ).read())`. Fix: run the import and store-path regexes on `$COMMAND`. Paths built from variables remain the accepted residual.
12. [M] (pre-existing) pr_merge.py:308. The predecessor's P3 must-do is not done: `XDG_STATE_HOME=$t at pr merge …` reads a relocated store, which has no deny rule. Exploiting it also needs a forged yes written through a variable-built path, so it is the accepted same-uid residual.
13. [M] (adjacent) block-dangerous-git.sh:310-321. The stack-lease force push never calls `require_confirmed`, so an owner `deny` on that branch does not apply. Armed runs only; rare.

Passes:
- The hook never emits `ask` (Codex fails open on it).
- Missing jq gives exit 2.
- A missing python or a crash in `git_rules` reads deny; a failed `park` gives PARKED.
- An empty session id writes no entry.
- A broken rules file or a non-normalized key reads deny; `+main` reads deny.
- `--all`, `--mirror`, `--force*`, wildcards and `@` are refused.
- With several pushurls, the strictest answer wins.
- Merge: deny beats any grant. The identity comes from the PR URL, and the base from `gh`.
- The `git_rules`, `set_rule` and `at.cmd_grant` fences are in place.
- A `claude`/`codex` resumed child has another ancestor PID, so the `timeout 5 codex exec resume` fence gap does not forge a yes.
- `no_owner`: the agent can unset it only in its own commands. It never turns deny into ask (the hook sees the harness env); it matters only together with finding 3.
- release.sh: no push remains. `VERSION` is checked against a regex at :38. The printed branch name is agent-chosen anyway, and the hook parses that line like any other push.

Unverified, for the execution worker:
- `git check-ref-format --branch '$B'; git check-ref-format --branch 'main)'`. Expected: both names echoed back (valid).
- In test-hooks.sh: `put_rules '{"github.com/acme/code":{"push":{"release/*":"deny"}}}'`, then `hk 'timeout 60 git push origin release/1' s0`. Expected: `exit=0`.

Codex subagents: whether the Codex payload carries `agent_id` is still untested (spike 2d).

## Tests at risk:
- The release-phrase and `protectedBranches` tests were removed together with those features and replaced by rules tests. That removal is justified.
- No tests exist for findings 1-4: a repo deny combined with an unresolved form, the shell-word branch names, the owner-grant.sh and `python3 -m grants` doors, and the userinfo in the key.

## Summary: FAIL. Three diff blocking findings: an unresolved destination falls to the looser `"*"` entry (finding 1), shell-word branch names read as allow (finding 2), and the owner's yes can be forged through unfenced doors (finding 3). Each has a small fix.
## Findings: 13 (C:4 I:4 M:5)