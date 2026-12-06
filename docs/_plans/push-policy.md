# Plan: per-repo git rules, replacing the typed release phrase (1.28.0)

Status: executed 2026-12-06 (P1 820ee85, P2 f1d1f1e, P3 336f892, P4 1088062, final fixes in the closeout commit); final review PASS after one ruling; release 1.28.0 pending the owner's go on the push.

Source: the owner's direction (2026-12-06): "i don't like the thing with release push 1.27.1. i would prefer having
in the config file where we set up and to tell for which repos in hub you can push and for which ones you cannot.
if i ask to push something, you should push it not tell me write this specific row"; "the rules should define if
agent can push to main, merge prs, push to develop, etc"; "also, there should be ask mode, when you can do it after
asking me".

## Owner decisions (2026-12-06)

1. Hub: "if so, then, for hub prs and pushes you the agent should have full access, no need to ask anything".
2. Merge phrase and grant: "ok, works for code".
3. Key by origin identity, and the setup command accepts a slug: "ok".
4. No per-repo `unattended` switch: "ok, but it should not be blocking, the agent should be working on osmething else
   if there is anything that is not blocked by that".

## Why

Today a push to `main`, `master` or `develop` is refused for every agent, and a plain yes does not count. The owner
pushes, or types `release push <X.Y.Z>`. The owner wants one setting per repo for what an agent may push and merge,
and an `ask` mode where a plain yes is enough.

The code now: `require_confirmed` refuses a protected target (`block-dangerous-git.sh:239-250`; list
`agents.protectedBranches`, `:137`). `release.sh --push` checks the typed grant (`release.sh:49-69`; `grants.py:39`,
`:250-285`, `:366-382`). A code-PR merge needs the merge grant (`pr_merge.py:327-330`); a hub PR needs none (`:291-309`).

## Scope

In:
- A rules file in the owner-grant store: `allow`, `ask` or `deny` for push (by destination and branch) and merge (by
  PR repo and base branch). One reader, `lib/git_rules.py` (not `push_policy.py`, the review-receipt gate).
- Enforcement in the push hook (`require_confirmed`) and in `at pr merge`; hubs push any branch with no question,
  hub PRs stay outside the `merge` rule.
- `ask` never stalls a run: `PARKED:` denial, chat question, one-use plain yes.
- `release.sh` stops pushing (the hook governs the push); the release phrase code is removed.
- Text and tests that state or pin the old rule; release 1.28.0.

Out:
- `at pr stack --push` force-with-lease (`block-dangerous-git.sh:261-275`): unchanged. Force push stays denied and is
  not a file key.
- A rule for raw `gh pr merge` in an unarmed session: gap documented.
- `agents.protectedBranches`, `is_protected`, the three assignments: kept; the review gate, patch-id base and stack
  reservation still read them (`push_policy.py:34`, `peer.py:132`, `pr_merge.py:263`, `:181`, `:219`).
- A harness prompt from a hook `ask`: cut (see `ask`). A per-repo `unattended` switch. Other users and opt-ins.

## Done when

- Without a file the defaults below apply. With the owner's file, a push to `develop` of a repo set to `allow`
  succeeds with no phrase; set to `deny` it is refused with `BLOCKED:` naming the file.
- An `ask` push or merge is denied with `PARKED:`; after the owner's plain yes the retry passes once; a yes with no
  pending item records nothing; a second retry parks again.
- A hub-marked repo pushes any branch with no question; deleting its remote default branch is still refused.
- Each bypass shape (`-c`, `--config-env`, `--git-dir`, `--work-tree`, `VAR=`, `env`, a `GIT_*=` or `export` earlier
  in the command) reads `"*"`; each destination gap in "Push" below has one test.
- No agent tool call writes the rules file or the pending store (Write, Edit, Bash hook tests).
- `grep -rn "release push" plugins scripts AGENTS.md` finds nothing (`docs/_plans`, CHANGELOG history excluded).
- A live check in Claude Code and Codex (P3) is recorded in the CHANGELOG entry.
- `python3 scripts/build.py --check` and `bash scripts/tests/run-all.sh` pass; 1.28.0 is tagged.

## Design

### The file and the owner commands

`$XDG_STATE_HOME/agents-template/grants/git-rules.json` (`store_root()`, `grants.py:48-50`; default
`~/.local/state/...`). It sits inside the fenced grant store, so every existing fence covers it: the `Write`/`Edit`
pattern `block-write-sensitive.sh:25,57-60`, the store-path ban `block-dangerous-git.sh:429-431`, and the
`at grant` write ban `:449-461` (only `show` and `check` pass `grant_reads`). No `at policy` command, no import fence.

```json
{ "github.com/owner/project_template": { "push": { "master": "ask", "release/*": "ask", "*": "allow" },
                                         "merge": { "master": "ask" } },
  "*": { "push": { "main": "ask", "master": "ask", "develop": "ask", "*": "allow" }, "merge": { "*": "ask" } } }
```

The owner writes it with a new `at grant rule` (`at.py:1958-2016`, parser `:2250`; writer beside `set_hub`,
`grants.py:226`, using `_write_all` `:199`). Owner shell only, with the `!` prefix:

| Intent | Command |
|---|---|
| allow push to develop in this repo | `! at grant rule . push develop allow` |
| ask before pushing master | `! at grant rule . push master ask` |
| allow any other branch | `! at grant rule . push '*' allow` |
| ask before merging into main | `! at grant rule . merge main ask` |
| a repo by identity or hub slug; the default for unlisted repos | `! at grant rule github.com/o/n push main deny`; `! at grant rule '*' push master ask` |
| remove a rule | `! at grant rule unset . push master` |
| mark the hub (existing) | `! at grant hub <path>` |

`.` is this checkout's origin identity (`grants.repo_identity`, `:219-223`); a slug goes through
`sup_workers._repos` (`sup_workers.py:404-422`) once, at write time, and the file keeps the identity. `at grant show`
lists the rules; `at doctor` (`at.py:1089`) prints this checkout's effective rules and, for a broken file, the parse
error.

### Matching

`check(identity, action, target)` returns `allow|ask|deny` and the matching rule. Order: the repo's exact key, then
its globs in file order (first match), then the `"*"` repo's entry the same way, then the built-in default (the `"*"`
entry above). A hub-marked identity (`grants.hub_marked`, `grants.py:244-247`) reads `push` `allow` for every
branch before the `"*"` entry; an explicit file entry for that repo overrides it. A broken or unreadable file,
or an unknown value reads `deny` everywhere, hubs and feature branches included.

### Push: key by the real destination (F1, F2)

The hook keys the push by the identity of where it really goes: the URL argument, else
`git -C <dir> remote get-url --push <remote>` (applies `pushurl` and `insteadOf`). With several `pushurl`s the hook
reads `get-url --push --all` and takes the strictest result. With no remote named it resolves one by
`git rev-parse --symbolic-full-name @{push}`, else reads `"*"`; never assume `origin`. With `PUSH_DIR_KNOWN` empty
(after `cd "$X"`, `:374`) a remote name reads `"*"`. A path or an unresolvable destination reads the `"*"` entry. When the segment carries `-c`, `--config-env`, `--git-dir`, `--work-tree` or a
`VAR=`/`env` prefix, or the command holds a `GIT_[A-Z_]*=`, `export` or `declare -x` anywhere, the hook reads
the `"*"` entry only: never a repo `allow` and never the hub marker, since those
shapes can change what the push does (`-c` and `--git-dir` are skipped unread at `:276-292`). One hook test per shape.

A destination that is not `plain_branch` (`:205-209`) after stripping `refs/heads/` (`HEAD:heads/main` reaches
`refs/heads/main` by git's DWIM rules) reads `deny`: "name the branch".

Deleting the remote default branch (`refs/remotes/<remote>/HEAD`, as `stack_lease_ok` reads it) or any branch that
the repo entry, the `"*"` entry or the built-in default names exactly reads `deny`, whatever the rule says. When the
default branch cannot be resolved (URL push, `git remote add`), every delete on that destination reads `deny`.
`PUSH_DELETE` already flows into `require_confirmed` (`:336-346`).

Only `require_confirmed` changes (F3). It asks `git_rules.py check`. `allow` runs `project_push_review` and
`require_review` exactly as the unprotected path does today (`:242`). `ask` and `deny` follow the next sections.
`is_protected` and `PROTECTED_BRANCHES` stay for their other users.

### Merge (F4)

Keyed by the PR url identity (`pr_merge.py:291`) and `pr["baseRefName"]`, for code PRs only. Hub PRs keep
`pr_merge.py:291-309`. `allow`: merges with no grant. `deny`: refuses even with a grant. `ask`: satisfied by either
the existing task or pack merge grant (`allow merge <ID>`, kept for supervisor runs) or a one-use plain yes
(pending-yes below, bound to `lease.session_id()`, which reads `CLAUDE_CODE_SESSION_ID` or `CODEX_SESSION_ID`).
Neither: `Merge pending:` as today and the run continues. The gate at `pr_merge.py:327-330` is the only edit.

### Release (F5)

`release.sh` keeps the commit and the tag and loses the push: delete `grant_call` (`:49-59`), the `--push` branch
and its gate (`:61-69`), `push_release` (`:70-79`), the re-push path (`:84-90`) and the `release push` messages
(`:12-13`, `:64-65`, `:187`). The last line prints the command:
`git push --atomic origin refs/heads/<branch>:refs/heads/<branch> refs/tags/v<X.Y.Z>:refs/tags/v<X.Y.Z>`.
Checked: the hook sees only Bash tool calls, never a push inside a script, so a script push would skip every rule.
The agent issues the printed command (`--atomic` is ignored `:305`; the tag refspec is skipped `:341`; the branch
refspec reaches `require_confirmed`). A release push is a push to the default branch and follows that branch's
`push` rule. There is no `release` key.

### `ask`: PARKED, chat question, one-use yes (F6)

Docs spike (not live): a hook `ask` prompts and shows `permissionDecisionReason`; under bypass-permissions hook
`ask` and `deny` are undocumented; in `claude -p` an `ask` becomes a denial whose reason goes to the model;
subagents are undocumented; Codex parses `"ask"` and does not support it. A harness prompt would fail in headless,
subagents and Codex, and it holds the tool call, which the owner ruled out. It is cut from 1.28.0; the base is the
same everywhere.

Flow, in every session:
1. The hook finds `ask`. It first looks for an unexpired (10 minutes) one-use grant for (identity, action, target,
   session). If one exists and `project_push_review`/`require_review` pass, it consumes the grant and the push
   passes; a later refusal does not burn it. This check comes before the `PARKED` test.
2. Else it writes one pending entry, `store_root()/git-rules/pending/<session>.json` (one-use grants sit in the same
   directory, covered by the fences): identity, action, target, time, session id (`PreToolUse` `session_id`,
   `block-dangerous-git.sh:9`) and the PID of the nearest `claude`/`codex` ancestor (`ps -o ppid=,comm=`). An empty
   session id, a subagent or any session whose id cannot be matched makes `ask` act as `deny`: `PARKED:` with no
   entry, and the parent session performs the push (B1; the binding is never dropped). It denies with a reason that
   starts `PARKED:` and names the action and branch. `BLOCKED:` means a `deny` rule: do not retry.
3. The agent writes `Needs you: <push or merge, branch, one line>` (`agents-core:ask`), parks that action and
   continues every task that does not depend on it (`execute-plan/SKILL.md:53-59`, `unattended-run/SKILL.md:197-200`
   already continue past a parked row). With nothing else to do, it waits for the answer.
4. The owner's reply is read by the existing UserPromptSubmit hook. `owner-grant.sh:22` prefilters on words (the `release` word goes);
   when `pending/<session>.json` exists (a shell `test -f`, so other prompts cost nothing) every prompt reaches
   python, so any non-yes prompt deletes the entry. The `session_id` is already read there (`:35`; move it before
   the prefilter). `from_prompt` (`grants.py:250-285`) gains `--session` and `--ancestor`; it accepts a yes only
   from the PID recorded in the entry (B2: `codex exec resume <id> yes` or `claude --resume` in a child has another
   ancestor).
5. Yes words: `yes`, `y`, `yep`, `yeah`, `ok`, `okay`, `sure`, `go ahead`, `do it`, `go`, `push it`, `merge it`. The word list is the
   owner's to change. Any other text, a longer message, a `<` or a prompt in a no-owner session counts as no yes. A yes with no pending
   item for that session, or one older than 10 minutes, records nothing. A recorded yes turns the pending entry into
   one one-use grant and deletes it.
6. The agent retries; step 1 passes it once.

With no owner present, `ask` acts as `deny` for that action only: the `PARKED:` reason is the same, step 4 never
happens, the agent parks it and reports at the end. The no-owner test is one helper shared with `from_prompt`:
`NO_OWNER_ENV` (`grants.py:41`), an `sdk` entrypoint (`:254`) and `AT_PEER_DEPTH` (`peer.py:57`; `dispatch-mode.sh:23`
and `session-drift.sh:12` already count it) (F7).

### Security note

With a rule set to `allow`, any agent session in that repo can perform the action without the owner asking in that
turn. The hook cannot see chat, so "only when the owner asked" is a prose rule. The owner accepts this trade for
`allow`; `ask` keeps a per-action confirmation. The file and pending store are fenced like the grants. Pending and grants sit
under `store_root()/git-rules/`; only `grants.py` writes the grant, `git_rules.py` exposes `check`, and `git_rules`
joins the import/script fence regexes (`:433-436`). The yes binds to session and harness ancestor PID. Same-uid
residuals, not chased: a child with another `XDG_STATE_HOME`; a path built from variables; `pr_merge.py` reads the
session from the environment, which the agent controls. A yes for another question is bounded by the 10-minute age
and delete-on-next-prompt.

## Existing solutions (searched)

- The grant store, its fences, `grants.record`/`_write_all`, the UserPromptSubmit path, `lease.session_id()`,
  `repo_identity` and `hub_marked`: reused. `grants.is_hub` (`:451-455`) needs PR file names, so no push can use it.
- `.config/repos.project.md` column: rejected, an agent can edit and commit it.
- `git config --local` keys: the smaller fallback; per checkout, and the Bash write fence applies only in an armed
  run (`block-dangerous-git.sh:576-592`, `test-hooks.sh:2240`).
- Seed `ask` rule `Bash(gh pr merge*)` (`seed/settings.json:39-41`): stays; an unarmed session keeps only that.
- Live checks: `scripts/tests/live/e5-watchdog.sh:46`, `e6-heartbeat.sh:48` (`claude --plugin-dir` per plugin);
  `test-codex-live.sh` with `AT_REQUIRE_CODEX_LIVE=1`. Outside: not searched.

## Phases

Execution: parallel (waves: 1: P1, P2; 2: P3; 3: P4) — P1 and P2 share no file or output; P3 needs P1's result and
P2's reader; P4 edits the files P3 changed.

### P1 — Live spike (no repo product code)

Shape: no committed code; throwaway scripts outside the repo; a result note appended to this plan.

- Claude Code with `--plugin-dir` per plugin: is `session_id` equal in the PreToolUse and UserPromptSubmit payloads;
  does a deny reason starting `PARKED:` reach the agent; do the same in a background subagent and a
  `dispatch-first` thread (`dispatch-mode.sh:14-16`: top-level `agent_id`): same session id, or none.
- Codex: the same checks with the hook-trust bypass the repo uses. Record, for later, whether a hook `ask` prompts
  under bypass-permissions.
- Also: `CLAUDE_CODE_SESSION_ID`/`CODEX_SESSION_ID` equals the UserPromptSubmit `session_id` (the merge path needs
  it); both hooks see the same nearest `claude`/`codex` ancestor PID, and a resumed child (`claude --resume`,
  `codex exec resume`) does not.
- A subagent with another id: `ask` acts as `deny` there (B1). If the ancestor binding cannot work, the Bash hook
  denies `claude`/`codex` runs with `--resume`/`-r`/`--continue`/`-c`/`resume`/`--last`, and the rest is the
  same-uid residual in the Security note.

### P2 — Reader, file, `at grant rule`

Shape: `lib/git_rules.py` at most 150 lines (load, match, hub, identity, `check`, CLI); `at grant rule` plus doctor
block at most +70 lines in `at.py`; `set_rule` at most +30 in `grants.py`; tests at most +140 in a new
`scripts/tests/test_git_rules.py`. No edit to hooks.

- Tests: defaults, exact over glob (file order) over `*`, hub default and override, broken file reads deny,
  no identity reads `"*"`, `unset`, slug resolved at write time.

### P3 — Enforcement, pending-yes, release

Shape: `block-dangerous-git.sh` net at most +60 (the `require_confirmed` body, destination resolve, shape
flag, delete rule, ancestor PID, fence regexes); pending store and yes in `git_rules.py`/`grants.py` at most +70; `owner-grant.sh` +12;
`pr_merge.py` +20/-4; `release.sh` net at most -30; hook tests at most +140 (one per F1 shape and B3 a-e gap, delete, parked, yes, ancestor); the push section of
`test-hooks.sh` runs under a temporary `XDG_STATE_HOME` (B7: it sets none before `:1521`).

- Hook, `pr_merge.py`, `release.sh` and the yes path as in Design.
- Live check before release (F11): the P1 setup again with the built plugin: one `PARKED:` push, a yes, the retry
  passes; a hub push; a `BLOCKED:` push. `bash scripts/tests/test-codex-live.sh` with `AT_REQUIRE_CODEX_LIVE=1`.
  Record both results in the CHANGELOG entry.

### P4 — Text, removal, tests

Shape: net negative: `grants.py` at least -35 lines (`RELEASE_PHRASE` `:39`, the docstring lines `:9`, `:16`,
`describe` `:168`, `release_push`/`end_release` `:366-382`, the `from_prompt` branch, `GRANT_PHRASE` `:438` word);
text net -20 lines; tests pruned to match.

- Text, each cut to one pointer at `agents-core:git-discipline` (the one place that names the file): `AGENTS.md:68`;
  `seed/AGENTS.md:59-68`; `block-dangerous-git.sh:135` and the denial text `:249`; `git-discipline/SKILL.md:86-114`,
  `:138-139` and `references/autonomy-levels.md:40-60`; `execute-plan/references/repo-scope.md:20-27`;
  `task-ledger/references/repos-and-autonomy.md:71-74`; `unattended-run/SKILL.md:181`;
  `supervise/SKILL.md:114-117`; `supervise/assets/supervisor.md:59`; plus `execute-plan/SKILL.md:53-59` and
  `unattended-run/SKILL.md:197-200` (a `PARKED:` action is a parked row, not a stop).
- One source of truth: levels say what the agent may do in the work (L2 pushes); the file says what may reach which
  repo and branch. A push needs both.
- Tests that change together: `test-hooks.sh:115-152`, `:276-299`, `:2028-2032`, `:2092-2095`, `:2227-2240`;
  `test-release.sh:111-142` and `:164`; `test_sup_ask.py:374`, `:417-431`.
- Release: CHANGELOG `## 1.28.0` dated from `date`; `python3 scripts/build.py`; `scripts/release.sh 1.28.0` (it
  tags, it no longer pushes). Remove the `release` word from the `owner-grant.sh:22` prefilter.
- Pushing 1.28.0 itself (F11): the installed plugin is 1.27.1 until `at update`, so the old gate is still active
  and an agent push to the default branch is refused. At release time the coordinator asks the owner, who either
  runs the printed push with `!` (the prefix skips the hook) or gives the go the installed gate needs. `at update`
  is no route: it may reinstall 1.27.1 from the marketplace source (`at.py:1325-1333`).

## Risks and unknowns

- A subagent or Codex session may carry another session id, or the ancestor binding may fail: P1 decides (fallbacks in P1).
- A mistaken hub mark opens every branch of that repo; extend the `set_hub` warning (`grants.py:235-238`).
- Force push on the hub stays `deny` (my reading, owner to confirm). The review-receipt gate is not hub-exempt: it
  applies only where the repo has a trusted review policy (`push_policy.py:60-62`) or `agents.peerRequired`
  (`block-dangerous-git.sh:168-174`), so a docs-only hub is not gated today; kept that way.
- No origin, or a path destination, reads `"*"`. Raw `gh pr merge` unarmed stays under the seed `ask` rule only.

## Critique history

- 2026-12-06 plan-critic round 1: REVISE (composite 2.4). Resolutions, each checked against the code:
  - F1-F12 all taken (F4 changed: `check(identity, action, target)`, `deny` beats a grant; F5: no `release` key,
    the script prints the push command; F12: `hub_marked` is `grants.py:244-247`). Docs spike folded in: harness
    prompt cut; PARKED, chat question and one-use yes are the base.
- 2026-12-06 plan-critic round 2: REVISE (composite 2.8). Each checked against the code (`:205-209`, `:305`, `:347-348`,
  `:433-436`, `test-hooks.sh:1521`); none rejected.
  - B1 taken, as ruled: the session binding is never dropped; `ask` acts as deny in a subagent, the parent pushes.
  - B2 taken, changed: harness-ancestor PID binding, verified in P1; fallback is the resume-flag deny plus residual.
  - B3 a-e taken, one test each; hook Shape ceiling +60. B4 taken (`store_root()/git-rules/`, writer in `grants.py`,
    `git_rules` in the fences). B5, B6, B7 taken as stated.
  - B8 taken, changed: the route is the installed 1.27.1 gate, asked of the owner at release time; option B dropped.
  - Non-blocking all taken except the yes-word change (owner default kept, noted as the owner's to change).
  - Critique allowance exhausted after round 2; the findings were applied without a third critique (coordinator
    decision), per agents-core:planning-workflow step 5.

## Execution notes

- Unresolved push destinations take the strictest rule of the whole file (changed from "`*` only" on a P3 security finding).
- `at pr merge --no-ask` added for subagents.
