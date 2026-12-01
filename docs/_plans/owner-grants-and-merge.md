# Plan: a run stops only where the owner said, and merges when the owner grants it

Status: approved 2026-12-01 (owner: "go on and execute the plan"), revised after the architecture reviews (D1a, D4a).

Source: a review of the downstream tracked run that 1.19.5 was built from, covering its last two days.
The evidence names that project, so it stays in `.local/`. Under a full-autonomy grant from the owner,
the run lost about 50 hours to stops it had no reason to make:

- **3.6 h:** a question on thresholds that a recorded default already answered.
- **41.6 h:** `Run: BLOCKED` on a list in which three blockers were stale. One was the question the
  owner had answered the day before.
- **5.1 h:** a Claude Code permission prompt on `gh pr merge` for the hub repo, at night. The owner had
  authorised that merge, and nothing told the owner about the prompt.
- **One last `BLOCKED`:** the same item again, after the closeout.

The owner's rules:

- "i am fine the agent to stop on merge, but i am not ok for it to stop on other stuff that i fng
  authorized".
- Merges can be granted too, before the task starts or during it.
- A merge waiting for the owner never holds up the work: "i get notified, and i will get to merge it
  when i come back. but if there are phases that are 'blocked' by this merge, this is not right. it
  should keep working as if it would be merged".
- "you should never ask for hub repos authorizations for merge prs, they should be automatically
  merged if open and branch removed on remote".
- The same rules hold under the supervisor: the owner sets its autonomy, up to full, and it decides.
- "you have full ownership over hub repos (downstream ones)", clarified as: "give to hub repos the
  autonomy of merging prs in hub repo on remote, because i don't wanna be bothered managing them too".
  The agent opens the hub PR, merges it on the remote and deletes the remote branch without asking.
  Changes still reach the hub default branch through a PR.

## Goal

- **Single session:** under an owner grant, `Run: BLOCKED` is accepted only for an item the task's
  `Owner only:` line names. Every other stop is sent back with "decide it, log a `Decision:` line,
  continue".
- **A pending merge is never a stop.** A code-repo PR the run may not merge notifies the owner and
  stays open. Work that depends on it continues on top of the PR branch, as if it were merged, and
  its own PRs are stacked on that branch. The run ends when every phase is done; the open merges are
  listed for the owner.
- **Hub PRs:** the run opens the hub PR, merges it on the remote and deletes the remote branch. None of
  it needs a grant or a question.
- **Code-repo PRs:** the owner can grant merges for a task or a pack, before the start or during the
  run. With the grant, the agent merges that task's own PRs once the gates pass.
- **Supervisor:** the owner sets an autonomy level per profile, pack or task (`strict`, `decide` or
  `full`). The supervisor tick decides within that level and escalates only what the level keeps for
  the owner.
- **Notifications:** a permission prompt during an armed run notifies the owner.

## Done when

- Every phase's checks are green.
- `bash scripts/tests/run-all.sh` passes.
- Every new hook path has a test showing it fails open. The merge gate and the grant commands are the
  exception: they fail closed.
- The release is tagged.

## Constraints

- No new runtime dependencies: bash, stdlib `python3` and `jq`.
- **Hooks never trap a session.** The stricter Stop check fails open, like the rest of
  `run-guard.sh`.
- **The merge gate fails closed.** If it is unsure (no grant, unreadable grant or verification, `gh`
  missing, CI unknown, hub status unclear), it refuses and names what is missing. Every refusal
  appends `Merge pending: <url> <branch> <gate>` to `state.md` and notifies the owner once per PR.
  The refusal is not a stop (D7): the run goes on, stacked on the PR branch.
- **Only the owner gives a grant or a level.** There are two ways in:
  - **Owner command, authenticated:** `! at grant …`. The `!` prefix runs in the owner's shell and
    skips tool hooks. The PreToolUse Bash hook denies `at grant` from an agent, and `sup_guard` never
    lists it.
  - **Typed message, filtered:** a `UserPromptSubmit` hook. That event also fires on turns the owner
    never typed: subagent and background-task reports, messages from other sessions, `/loop` and
    scheduled turns, `claude -p` workers, supervisor wakes and watchdog resumes. So the hook records
    a grant only when all of these hold (D1a):
    - the whole prompt, trimmed, consists only of grant phrases, one per line, with no other text;
    - the prompt has no `<`, so no notification or teammate wrapper;
    - `AGENTS_NO_OWNER_INPUT` is unset. `sup_workers.py` and `run_watch.py` set it on every session
      they start or resume, and `AGENTS_SUPERVISOR`/`AGENTS_SUP_TASK` count the same;
    - the scope's repo key is the session's own repo (from `.cwd`).

    Each recorded grant is echoed as a JSON `systemMessage`, which the owner sees, and sent through
    `notify_owner GRANT`, so a forged grant is visible at once.
- **Codex.** Codex has `UserPromptSubmit` and no `Notification` event. `render_codex_hooks` gets an
  event allowlist: Codex keeps `UserPromptSubmit` (the same filters apply) and drops `Notification`.
  A `build --check` test pins the generated file.
- **What counts as the hub (fail closed).** A PR's repo is the hub only when one of these holds:
  - it carries an explicit owner marker: `! at grant hub <path>` writes a `hub.json` in the grant
    store under that repo's key, fenced like every grant, and records the hub's `host/owner/name`.
    A PR counts only when its URL names that recorded repo. Neither a git config marker nor local
    remotes are trusted, because agents can write `.git/config`;
  - it holds the task ledger (`docs/tasks_manager/`), the run's code lives elsewhere (`code_repo:` in
    `state.md`, or other repos in the `Repos` row), and every file the PR changes sits under `docs/`
    or `.config/`, with at least one under `docs/tasks_manager/`.

  Anything else is a code-repo PR. A repo that holds both code and the ledger is a code repo unless a
  marker says otherwise. A single-repo project has no hub.
- No downstream names in anything committed.

## Phases

The phases run in order 1 to 7. Each is committed on its own. Line ceilings are rough, for the size
review.

### Phase 1: one grant store, the owner paths, and the shared matchers

**Problem.** A grant tied to a session never reaches supervisor workers, which are headless sessions
the owner never types into.

Files (about 450 changed lines, half of them tests):

- new `plugins/agents-core/lib/grants.py` (store, phrase parser, hub test, `owner-only` matcher)
- `plugins/agents-core/lib/at.py` (`at grant`)
- new `plugins/agents-core/hooks/owner-grant.sh` (`UserPromptSubmit`)
- `plugins/agents-core/hooks/hooks.json`, `scripts/build.py` (`render_codex_hooks` event allowlist)
- `plugins/agents-core/hooks/block-write-sensitive.sh`
- `plugins/agents-core/hooks/block-dangerous-git.sh` (deny `at grant` from agent Bash)
- `plugins/agents-core/lib/sup_guard.py`, `plugins/agents-core/lib/sup_workers.py`,
  `plugins/agents-core/lib/run_watch.py` (set `AGENTS_NO_OWNER_INPUT`)
- `plugins/agents-core/hooks/tests/test-hooks.sh`, `scripts/tests/test-at.sh`,
  `scripts/tests/test-build.sh` or its equivalent

Steps:

1. **Store.** The store lives at `${XDG_STATE_HOME:-~/.local/state}/agents-template/grants/<repo-key>/`,
   with one JSON file per scope: `task-<ID>.json`, `pack-<name>.json` or `profile-<name>.json`. Each
   file is `{"merge": bool, "level": "strict|decide|full", "by": "owner", "how": "chat|command", "line": "<owner text>", "ts"}`.
   `grants.py` is the only reader and writer. Lookup is task over pack over profile. A merge grant on
   a profile is refused: merges are granted per task or pack (D2).
2. **Owner phrases.** One per line, case-insensitive, under the D1a filters:
   - `allow merge <TASK-ID|pack NAME>`
   - `revoke merge <TASK-ID|pack NAME>`
   - `autonomy <strict|decide|full> <TASK-ID|pack NAME|profile NAME>`

   On success the hook prints `{"systemMessage": "Recorded for <scope>: merge allowed; level full"}`
   and calls `notify_owner GRANT`. The `GRANT` kind is added to `notify_owner`.
3. **Owner command.** `at grant merge|revoke|level <level> <scope>` does the same from a shell, run as
   `! at grant …`. It is the only command; there is no `at sup autonomy`.
4. **Shared matchers in `grants.py`.**
   - `is_hub(repo, pr_files, state)` implements the Constraints rule.
   - `owner_only_match(reason, owner_only_line)` matches only a whole comma- or semicolon-separated
     item of the line, compared after normalising case and spaces, and never a substring. The generic
     item "anything that loses data or evidence" matches only a reason that starts with `data-loss:`
     and names the path or command.

   `run-guard.sh` and the supervisor call these through `at grant check …` with a 5 s timeout. The
   Stop hook fails open on a timeout; the merge gate fails closed.
5. **Lifetime.** A grant ends when its task is archived, its pack closed, or the owner revokes it.
   `at run-guard status` and `at sup status` print the grants in force, each with its owner line.
6. **Fence.** `block-write-sensitive.sh` denies `Write`/`Edit` under `grants/`. The Bash hook denies
   `at grant` and any command that names the store path.

Checks:

- each phrase as a whole prompt → the right file, a `systemMessage`, a notification;
- a phrase with any other text in the prompt → nothing;
- a prompt wrapped in `<task-notification>` or a teammate tag → nothing;
- `AGENTS_NO_OWNER_INPUT=1` or `AGENTS_SUPERVISOR` set → nothing;
- a scope for another repo key → nothing;
- `revoke` → merge false; a profile merge grant → refused;
- task inherits from pack, and the task's own file overrides;
- `owner_only_match`: whole item → match; substring or "anything that loses data" without
  `data-loss:` → no match;
- `is_hub`: marker → hub; ledger repo with code elsewhere and a docs-only PR → hub; the same repo
  with a PR that touches code → not hub; a mixed ledger and code repo with no marker → not hub;
  a single-repo project → not hub;
- agent Bash `at grant …` → denied; `Write` to the store → denied;
- the generated `hooks.codex.json` has `UserPromptSubmit` and no `Notification`;
- the hook fails open on no `jq`, an unwritable dir or a bad payload, and records nothing.

### Phase 2: `at pr merge`, hub auto-merge, and the raw merge fenced

Files (about 550 changed lines, half of them tests):

- `plugins/agents-core/lib/at.py` (`at pr merge`, `at pr stack`, `at pr status`)
- `plugins/agents-core/lib/peer.py` (`stamp_ok`: a Python reader of the push gate's patch-id stamp)
- `plugins/agents-core/hooks/block-dangerous-git.sh` (fence `gh pr merge` and `gh api …/merge`)
- `plugins/agents-core/hooks/lib/run-open.sh` (`run_guard_armed <session>`, reused by the fence)
- seed `.claude/settings.json` (allow `Bash(at pr merge:*)`)
- `plugins/agents-core/skills/git-discipline/references/autonomy-levels.md`
- `plugins/agents-core/skills/git-discipline/SKILL.md`
- `plugins/agents-core/skills/execute-plan/SKILL.md` (step 2 "No level authorizes merge" and closeout)
- `plugins/agents-tasks/skills/complete-task/SKILL.md` (closeout merges the hub PR)
- `scripts/tests/test-at.sh`, `plugins/agents-core/hooks/tests/test-hooks.sh`

Steps:

1. **`at pr merge <PR> --task <TASK-ID>`** reads the PR's files and calls `grants.is_hub`.
   - **Hub PR:** merge when it is open, has no conflicts and no failed check. For a hub, no checks
     counts as passing. No grant is needed. Merge with the repo's default method, then delete the
     remote branch. A local branch checked out in a worktree stays, and the output says so.
   - **Code-repo PR:** refuse, naming the failed gate, unless all of these hold:
     - the task or its pack has a merge grant;
     - the repo is in the task's `Repos` row, or is the run's `code_repo:`;
     - the PR is a `PR: <url>` line in its `state.md`;
     - it is mergeable;
     - at least one check exists, every check is green and none is pending (no checks → refused);
     - when the repo has `agents.peerRequired`, `peer.stamp_ok` finds a stamp for the PR head,
       computed in the `code_repo` checkout against the PR's base branch, after fetching the head
       there;
     - verify passed: the latest `### … - Verification` entry in the task's execution log says
       `Verdict: PASS`, or, for a plan without the ledger, `state.md` has a `Verified: PASS` line
       newer than the PR head commit. Missing or unreadable → refused.

     On success, merge, delete the remote branch, and append `Merged: <url> <sha> <time>` to
     `state.md`. On any refusal, append `Merge pending: <url> <branch> <gate>`, call
     `notify_owner MERGE` (a new kind, keyed by the PR url so each PR notifies once), and exit 3 with
     the stacking hint below. When a later `at pr merge` or `at pr status` sees the PR merged by the
     owner, it appends `Merged:` and the pending line no longer counts.
2. **Stacking (D7).** A phase or task whose work needs an unmerged PR does not wait for it:
   - its branch starts from the pending PR's head (`at pr stack <url>` creates the next branch
     there, in the code repo), never from the default branch;
   - its PR is opened with the pending PR's branch as base, so the owner sees a chain and GitHub
     retargets it to the default branch when the base is merged and deleted;
   - its checks run on the stacked tree, which is the tree the merge will produce;
   - if the owner merges the base with a squash, `at pr stack --rebase` rebases the stacked branch
     onto the new default branch (`git rebase --onto`), runs the checks again, and force-pushes the
     run's own stacked branch with lease. Its own branch is the one exception to no force push.

   The supervisor does the same for packs: a child that depends on a sibling's pending code PR is
   started on that PR's branch. Hub PRs are never pending: they merge.
3. **Closeout.** `agents-core:execute-plan` closeout and `agents-tasks:complete-task` open the hub
   PR, if the hub branch is not the default, and run `at pr merge` on it in the same step. A hub PR is
   never a question or a stop. On refusal (a conflict or a failed check), they fix it and retry once,
   then park with a note. Code PRs still pending at closeout are listed in the closeout report and
   the final notification (`notify_owner DONE` with "N merges wait for you: <urls>"). The task stays
   in `_todos/` with `Status: in_progress` and an `Awaiting merge: <urls>` log line until they merge; it is archived by
   `agents-tasks:complete-task` once `at pr status` sees every `Merge pending:` PR merged.
4. **Fence.** `run_guard_armed` finds the marker by `session_id`. In an armed run, or with
   `AGENTS_SUPERVISOR` set, `block-dangerous-git.sh` denies `gh pr merge` and `gh api` calls on
   `/merge` paths, and points to `at pr merge`.
5. **Permissions.** The seed adds the allow rules `Bash(at pr merge:*)`, `Bash(at pr stack:*)` and
   `Bash(at pr status:*)`, because the gates sit in
   `at`. The existing `Bash(gh pr merge*)` ask rule stays for unarmed sessions; in armed runs the
   fence denies the raw command before it can prompt.
6. **Docs.** `autonomy-levels.md` gets two rules:
   - hub PRs are opened, merged on the remote and their branch deleted by the run, with no grant;
   - a code-repo merge sits outside every level and needs an owner merge grant, through
     `at pr merge`;
   - without the grant the PR waits for the owner and the work stacks on it; it never stops the run.

Checks, with `gh` stubbed:

- hub PR (marker) open and clean, no grant → merged, remote branch deleted;
- hub PR with a conflict or a failed check → refused, `Merge pending:` written;
- mixed ledger and code repo, no marker → treated as a code PR, refused with no grant;
- code PR with no grant → refused, `Merge pending:` written, one notification; a second refusal of
  the same PR → no second notification;
- `at pr stack <url>` → new branch at the PR head; a PR opened from it has the PR's branch as base;
- base merged by squash → `at pr stack --rebase` rebases onto the default branch and pushes with lease;
- the owner merged the PR → `at pr status` writes `Merged:`;
- code PR with grant, green checks, stamp and verify PASS → merged, `Merged:` written;
- red, pending or no CI → refused;
- verify `GAPS`, missing, or unreadable → refused;
- PR not in `state.md` → refused; repo outside `Repos` → refused;
- missing stamp under `peerRequired` → refused;
- raw `gh pr merge` in an armed run → denied; unarmed → untouched.

### Phase 3: `BLOCKED` only for owner-only items (single session)

Files (about 200 changed lines):

- `plugins/agents-core/hooks/run-guard.sh`
- `plugins/agents-core/skills/execute-plan/SKILL.md`
- `plugins/agents-core/skills/execute-plan/references/run-state.md`
- `plugins/agents-core/skills/unattended-run/SKILL.md`
- `plugins/agents-core/hooks/tests/test-hooks.sh`

Steps:

1. **Typed reasons.**
   - `Run: BLOCKED owner-only: <one item of the task's Owner only line>`;
   - `Run: BLOCKED owner: <text>` stays valid only for a run with no grant.
2. **Strict mode.** A run is strict when any armed task has an `### Unattended run` section or any
   grant record. A strict run lets `BLOCKED` through only for an `owner-only:` reason that
   `at grant check owner-only` matches.

   A merge is never a stop reason, in a strict run or not. `BLOCKED merge: …` (or any `BLOCKED`
   naming a PR) is sent back with: "A merge waiting for the owner does not stop the run. Run
   `at pr merge`; if it refuses, the owner is notified. Stack the next work on the PR branch with
   `at pr stack <url>` and continue." Everything else is sent back, counted like any send-back, with:
   "This run has an owner grant. Decide this inside `Authorised`/`Defaults`, add a `Decision:` line,
   continue. Only an `Owner only:` item may stop it."

   When every row is committed and only `Merge pending:` PRs remain, the run is finished: the guard
   ends it as done, and the final notification lists the pending merges.
3. **Default `Owner only:`.** The section's default becomes "code-repo merge (unless granted),
   release, deploy, anything that loses data or evidence". It never lists hub PRs. "code-repo merge"
   there means the agent does not merge; it does not mean the run stops (D7). The owner confirms
   this line when the section is written (`agents-core:unattended-run` step 4). Chat grants live in
   the store only, not copied into the task file.

Checks:

- strict run, `BLOCKED owner: give the rulings` → sent back;
- any run, `BLOCKED merge: <url>` with open rows → sent back with the `at pr stack` hint;
- every row committed, `Merge pending:` lines present → run done, notification lists the PRs;
- strict run, `BLOCKED owner-only: release` with `Owner only: release` → through;
- strict run, `BLOCKED owner-only: anything that loses data` → sent back;
- no section and no grant → today's behaviour;
- `AGENTS_SUPERVISOR` set → no strict check here (Phase 5 covers workers);
- unreadable task file or `at grant check` timeout → fails open.

### Phase 4: supervisor autonomy levels

**Problem.** The tick answers a worker only inside `Authorised`/`Defaults` and escalates everything
else, so an owner who grants full autonomy still gets questions.

Files (about 300 changed lines):

- `plugins/agents-core/lib/sup_tick.py` (`TICK_RULES` per level)
- `plugins/agents-core/lib/sup_ask.py`
- `plugins/agents-core/lib/sup_guard.py` (`at pr merge` in the tick table, always)
- `plugins/agents-core/lib/sup.py` (`at sup status` shows levels; `ready --pack`)
- `plugins/agents-core/lib/sup_state.py` (docstring)
- `plugins/agents-tasks/skills/prepare-pack/SKILL.md`
- `scripts/tests/test-at.sh` (sup tests)

Steps:

1. **Level lookup.** The tick reads the level through `grants.py`, task over pack over profile. The
   default is `strict`, today's behaviour.
2. **Tick rules per level.**
   - `strict`: as today.
   - `decide`: answer every worker question with the option the tick would recommend, written as
     `Decision:` in the answer text, which the worker copies into `state.md`. Escalate only:
     - `Owner only:` items (matched by `owner_only_match`);
     - anything that loses data or evidence.

     A refused code-repo merge is never escalated as a question: `at pr merge` already notified the
     owner, and the dependent children start stacked on the PR branch.
   - `full`: as `decide`, except the tick also decides `Owner only:` items itself, with a `Decision:`
     line naming the level. It still escalates data or evidence loss.
     The owner who sets `full` has taken the owner-only list back.

   `at pr merge` sits in the tick table at every level, because the gate enforces the grant. Hub PRs
   merge at every level, by the worker at closeout or by the tick after `at sup land`. At every level, a pending code PR never parks a task or blocks a dependent
   child.
3. **Escalation filter.** At `decide` or `full`, `at sup escalate` refuses an escalation that does
   not match the escalate list of its level, and tells the tick to decide. It uses `grants.py`.
4. **Pack readiness.** `at sup ready --pack` prints the level and the merge grant the pack will run
   with, so the owner sees them at playback.

Checks:

- at `strict`, a question outside `Defaults` → escalated, as today;
- at `decide`, the same question → answered, with the `Decision:` text;
- at `decide`, an `Owner only:` item → escalated; at `full` → decided;
- at `full`, a data-loss item → escalated;
- a child whose sibling's code PR is pending → started on that PR's branch, not parked;
- at `decide`, a plain escalation → refused;
- `at pr merge` is in the tick's allowed commands;
- a level set on a task overrides the pack's.

### Phase 5: workers stop only for owner-only items (supervisor)

Files (about 120 changed lines):

- `plugins/agents-core/hooks/run-guard.sh` (the supervised branch)
- `plugins/agents-core/lib/sup_ask.py`
- `plugins/agents-core/skills/unattended-run/SKILL.md` (the "Under a supervisor" paragraph)
- tests as above

Steps:

1. At `decide` or `full`, a worker's `at sup ask` question goes to the tick as today. The tick
   decides per Phase 4.
2. A worker's `Run: BLOCKED` under `AGENTS_SUPERVISOR` goes through Phase 3's strict check. Anything
   other than an allowed `owner-only:` is sent back (a merge reason gets the `at pr stack` hint) with "ask the supervisor with
   `at sup ask`, it decides at level <level>".

Checks:

- a supervised worker at `decide` ending on `BLOCKED owner: x` → sent back with the `at sup ask` hint;
- `BLOCKED owner-only: release` → through;
- at `strict` → today's behaviour.

### Phase 6: permission prompts notify the owner

Files (about 100 changed lines):

- `plugins/agents-core/hooks/run-guard.sh` (a `notification` entry point reusing `notify_owner`)
- `plugins/agents-core/hooks/hooks.json` (`Notification`, matcher `permission_prompt`; Phase 1's
  allowlist keeps it out of the Codex file)
- `plugins/agents-core/hooks/tests/test-hooks.sh`

Steps:

1. Add the `PROMPT` kind to `notify_owner`. In an armed run, a `Notification` event with
   `notification_type` `permission_prompt` calls `notify_owner PROMPT "<message>"`. The event key is
   the hash of the message, so a repeated prompt notifies once.
2. A supervised worker raises the same prompt as a watcher notice (`at sup` queue, kind `prompt`),
   not as a direct notification.

Checks, with a stub notify command that records its calls:

- armed run with a prompt payload → one recorded notification; the same payload again → none;
- not armed → none;
- supervised → a queue notice;
- no `jq` → fails open.

### Phase 7: release

`scripts/release.sh 1.20.0`. The CHANGELOG says:

- hub PRs now merge on their own, and what marks a hub;
- how to give `allow merge` and `autonomy` grants: a prompt holding only the phrase, or `! at grant`;
- the seed allow rule for `at pr merge`, which a repo that owns its `.claude/settings.json` adds by
  hand;
- Codex takes typed grants too, and gets no prompt notification.

## Order

Phase 1 holds the store and the shared matchers that every later phase calls. Phase 2 writes the
`Merge pending:` lines and the stacking command that Phase 3's send-back points to, so it comes
first. Several files are touched
by more than one phase (`at.py` in 1 and 2, `block-dangerous-git.sh` in 1 and 2, `run-guard.sh` in
3, 5 and 6, `execute-plan/SKILL.md` in 2 and 3, `sup_guard.py` in 1 and 4). The phases therefore run
one after another, in one session, in the order 1 to 7, each committed before the next starts.

## Decisions

- **D1** (owner, 2026-12-01): grants come from the owner's own typed message, read by a
  `UserPromptSubmit` hook, or from an owner command. An agent never gives itself one.
- **D1a** (orchestrator, 2026-12-01, from the architecture reviews): the typed-message path keeps
  the owner's choice but records only a prompt that is nothing but grant phrases, with no wrapper,
  outside supervisor and watchdog sessions, for the session's own repo, and every grant is shown to
  the owner and notified. `! at grant` is the authenticated path. See Risks for what is left.
- **D2** (owner): a merge grant covers the task's or pack's own code PRs, in its `Repos`, until the
  task is archived or the pack closed.
- **D3** (owner): code-repo merge gates are green CI, a review stamp on the head commit, no conflicts,
  and a passed verify.
- **D4** (owner): hub PRs are merged when open and their remote branch deleted, never asked, in every
  mode.
- **D4a** (orchestrator, from the reviews): hub detection fails closed. A marker, or a docs-only PR
  in a ledger repo whose code lives elsewhere, makes a hub PR. Everything else is a code PR.
- **D5** (owner): the supervisor gets the levels `strict`, `decide` and `full`, which the owner sets
  before or during a run. `full` differs from `decide` in that the tick also decides `Owner only:`
  items.
- **D7** (owner, 2026-12-01): a merge waiting for the owner never stops the work. The owner is
  notified and merges on return. Work that depends on the PR continues on its branch, as if merged,
  with stacked PRs. Only `Owner only:` items stop a run.
- **D6** (owner, 2026-12-01): the owner does not manage hub PRs. The run opens them, merges them on the
  remote and deletes the remote branch, never asking. There is no direct push to the hub default branch.

## Risks

- **A forged typed grant.** A turn the owner did not type that is nothing but `allow merge X`, with no
  wrapper, in a session with no `AGENTS_NO_OWNER_INPUT`, would still record. Two things limit it.
  Each grant is shown and notified at once, and the owner can revoke it. Every code merge still needs
  green CI, a stamp and a passed verify. `! at grant` has no such gap.
- **An agent can still write the store with a shell trick.** The fences catch the plain cases. The
  standing rule against routing around hooks covers the rest. Each record carries the owner's line,
  and `at run-guard status` and `at sup status` show it.
- **A merge grant names a task, not a repo or a PR.** The `code_repo:`, `PR:` and `Verified:` lines
  and the peer stamps are written by the agent, so a grant for a task can merge any PR the agent ties
  to that task. The owner's controls are the grant itself, CI, and the notice sent for every granted
  merge.
- **The stacked-branch force push trusts local git state.** The push gate's exception reads the
  default branch from `origin/HEAD` and the protected list from git config. An armed run may not run
  `git remote set-head` or write `agents.protectedBranches`, but `git update-ref`, `include.path` or a
  direct `.git/config` edit can still change them, and on a case-insensitive remote `Main` can alias
  `main`. These are the same-uid limit; the push is pinned to `refs/heads/<branch>` and needs a
  `Stack:` line.
- **The no-marker hub rule trusts local repo identity.** It applies only to docs-only PRs that touch
  the ledger; a marker (`! at grant hub`) removes the guess.
- **The `Owner only:` line is written by the agent.** The owner confirms it when the section is
  written. `owner_only_match` takes whole items only, so a reason cannot quote the generic item to
  get through.
- **Strict mode could send back a real owner-only stop.** That happens when `Owner only:` misses an
  item. The send-back cap (5) still lets it through. The fix is to name the item.
- **Strict mode is a nudge, not a lock.** A strict run can still stop through `Run: WAITING` (no job
  registry proves the job is live), through an `Owner only:` line the agent wrote itself, or after the
  cap of 5 send-backs. That is the same-uid limit; the owner sees every stop in `at run-guard status`.
- **Stacked work can need a redo.** If the owner rejects or reshapes a pending PR, the PRs stacked on
  it need a rebase or a rework. The chain is visible in the PR bases and `Merge pending:` lines, and
  the checks run again after each rebase.
- **A hub with no marker that changes more than docs.** It is treated as a code repo: no auto-merge,
  and the PR waits for the owner while the work stacks on it. That is the safe side. The fix is `! at grant hub <path>`.
- **The `UserPromptSubmit` payload format can change.** The hook then records nothing. A missing
  grant means stops and owner-only merges, which is the safe side.

## Execution log

- 2026-12-01T06:58:09: execution started (large mode, runtime claude), base 629226f. Run state in
  `docs/_plans/_runs/owner-grants-and-merge/`.
- 2026-12-01T07:20: architecture review. plan-critic REVISE (4 blocking), Codex peer BLOCKED (2
  blocking). Both found: `UserPromptSubmit` fires on turns the owner never typed; hub detection failed
  open; Codex has `UserPromptSubmit` but no `Notification`, and `build.py` filtered nothing; Phase 2
  depended on Phase 3. Reconciled in the plan: D1a typed-grant filters plus visible confirmation, D4a
  fail-closed hub, Codex event allowlist, old Phases 2 and 3 swapped with a `Merge refused:` line as
  their seam, shared matchers in `grants.py`, a named stamp reader and verify evidence, `at sup
  autonomy` dropped, profile scope added, `full` defined, missing gate tests and line ceilings
  added. Not re-reviewed: every required change was taken as stated.
- 2026-12-01T07:40: owner change (D7): a pending merge never stops the run; dependent work stacks on
  the PR branch (`at pr stack`), the owner is notified and merges on return. Phases 2-5 updated;
  `Merge refused:` became `Merge pending:`. Phase 1 unaffected.
- 2026-12-01: phase 1 security review: the hub marker moved from `git config agents.hubRepo` (agent
  writable) to the owner grant store (`at grant hub`). `claude -p`/`codex exec` with a grant phrase
  is fenced, and the hook skips headless entry points.
