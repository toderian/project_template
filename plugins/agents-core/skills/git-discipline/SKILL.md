---
name: git-discipline
description: "Branch, commit, squash and push rules plus the autonomy ladder (L0-L3). Use when deciding where to commit, whether to branch, how to write commit messages, when squashing task commits, or when a push/force/reset is being considered."
metadata:
  source: [_base/AGENTS.md, playbooks/conventions/autonomy-levels.md]
---

# Git Discipline

## Purpose

Canonical branch, commit, and push rules for agent work, plus the autonomy ladder (L0-L3) that caps how
far an agent loop may go without asking again. Other skills point here instead of restating these rules.

## Determine repo mode

Before code edits, determine the repo mode from the user request, project-specific `AGENTS.md`, task
metadata, `.config/repos.project.md` when present, or current repo convention. `.config/repos.project.md`
is a default registry; explicit user instructions, task files, and repo-specific `AGENTS.md` override it.

If no `.config/repos.project.md` exists in a template-inherited downstream repo, default to the repo's
configured default branch (`main` or `master`). If already on a non-default branch, ask before
continuing. Do not create a feature/task branch merely because commits will be made.

**Downstream template-maintenance repos**: work directly on the default branch. Do not create feature
branches unless the user explicitly asks or host/CI policy requires it. If the session starts on a
non-default branch, ask before continuing or switching.

**Working/product repos**: work on the current/default branch unless a user instruction, task file,
issue, repo-specific `AGENTS.md`, or `.config/repos.project.md` row says `task-branch`.

Once a task branch is authorized, use its explicit or recorded name. For a new branch, apply the
repo's naming convention automatically. If it has none, use `task/<TASK-ID>` for a tracked task
or `task/<short-kebab-case-slug>` for an untracked plan. Record the chosen name at startup and
reuse it on resume. A routine name needs no owner confirmation. Check an existing branch's
association with the task before reusing it. Create nested branches only on explicit request.

One branch and one pull request per repo for a parent task. Its child tasks and parallel lanes commit to
that branch; a lane's local branch is merged into it and deleted, never pushed as its own pull request.
The owner reviews one diff per repo, and a branch per child leaves stacks nobody merges. A task on a
branch is delivered when the branch is pushed and its pull request is open, or, where the rules ask
or deny, when a `Needs you:` line names the push: a finished branch that exists only locally is not
done. `at worktrees` lists the repo's worktrees; with the owner's yes, `at worktrees prune --yes` removes
the clean ones whose branch is merged or whose upstream is gone.

Before a pull request is opened or marked ready, do every line of the `ship checklist` in the Commands part of
the repo's `AGENTS.md` (a version bump, a merge of the base branch, a demo mode, a dev URL) and say in the pull
request which lines you did. A repo without that line has no checklist; an owner who repeats such a step in
chat is naming a line to add there.

For a new task branch, use the requested base, otherwise the repo's configured integration
branch or, when unspecified, its default branch. In `ask` mode, use any work-mode and base
decisions already supplied by the user or task.
Ask only about an unresolved checkout or base choice that changes where the work lands.
Include the derived branch name as information if that choice needs a question.

`Work mode` values (`default-branch` / `same-branch` / `task-branch` / `read-only` / `ask`) and the
`Autonomy max` ceiling are recorded per repo in `.config/repos.project.md`; work mode decides *where*
work happens, autonomy decides *how far* it may go, and the strictest rule wins.

## Commit discipline

Commit after each coherent, reviewable slice: one task slice, one plan phase, one bug fix, or one
documentation batch. Do not commit every tiny edit, and do not leave a large completed task as one
uncommitted dump.

When asked to commit:

- use a concise conventional summary line with a prefix such as `feat:`, `fix:`, `chore:`, `docs:`, `test:` or `refactor:`
- always include a commit body, not only a one-line summary
- structure the body as What changed / Why / Checks, each a few high-signal lines
- stage only files that belong to the completed slice; never sweep in unrelated dirty changes
- run relevant checks first, or state clearly why they could not be run

Example:

```text
feat: add retry backoff to sync client

What changed:
- Added exponential backoff with jitter to the sync client retry loop.

Why:
- Transient network errors were causing immediate retries and rate-limit bans.

Checks:
- npm test: pass
- manual retry simulation: pass
```

This is the one definition of the commit format; other skills point here. A phase commit of
`agents-core:execute-plan` (made by `at task phase commit`) adds two lines under `Checks:`:
`- reviews: spec <PASS|FAIL>, quality <PASS|FAIL>, security <PASS|FAIL|n/a>; rulings: <n>` and
`- size: +<A>/−<D>, code net <±N>, test net <±M>; flagged: <files or none>`.

Task progress files are part of the work. When implementing a tracked task, update phase checkboxes,
`Updated`, `Last executed`, and the append-only execution log as work progresses.

## Push discipline

The owner's rules file decides what an agent may push and merge: `allow`, `ask` or `deny` per repo, action
(`push`, `merge`) and branch or glob. Only the owner writes it: `! at grant rule <.|*|host/owner/name>
<push|merge> <branch|glob> <allow|ask|deny>` (`rule unset ...` removes one); `at doctor` prints it.
Before `at update` puts a current `at` on PATH, the `PARKED:` message prints the same command as
`python3 <plugin>/lib/at.py grant rule ...`.
Defaults: a push to `main`, `master` or `develop` asks, any other branch is allowed, a merge asks. A repo
marked hub (`! at grant hub <path>`) allows a push on every branch. Force push is always refused. A push
whose target the hook cannot resolve (bare `git push` after `cd`, `--all`, `--mirror`,
`push.default=matching`) takes the strictest rule of the file; name the remote and branch instead.
The autonomy level says what the agent may do in the work (L2 pushes); the rules say what reaches which
repo and branch. A push needs both. The `block-dangerous-git` hook answers with the rule:

- `allow`: the push goes on to the review gates.
- `PARKED:` (an `ask` rule): the action did not run. Ask the owner in chat, naming the branch and the
  commits. Keep a `Needs you:` line and go on with work that does not need it. The owner's plain yes
  (yes, ok, sure, go ahead, do it, push it, merge it: alone in the message, within 10 minutes) releases
  that one action: retry it once. A subagent cannot ask: report the parked action to the parent session.
- `BLOCKED:` (a `deny` rule, or force push): do not retry. The owner changes the rule.

**The check before a push.** A code checkout that carries `.agents/checks.json` passes `at check` on the
commit it pushes; the hook refuses the push without that commit's stamp. That hook sees an agent's push
only: `at check --install-hook`, run once per code checkout, adds a git `pre-push` hook that asks for the
stamp on every push, the owner's shell included. `at check` runs the list's
commands (lint, typecheck, build, the fast tests) and flags what the branch adds since its base: a module
only tests import, a test file named after a review round or a task, a fixture over 1,000 lines, tests
and fixtures over three times the runtime code. For each flag, delete the code or wire it in. A flag that
is right as it stands (a module loaded by name) gets an `accept` entry with a `reason` in the list, in
the same commit, where the reviewer and the owner read it. Keep the list's commands under about ten
minutes; the long suite stays a task check. The format is in the header of `lib/check.py` in the
agents-core plugin.

No typed phrase exists: the rule decides, and under `ask` a plain yes releases the push. In the
agents-template repo `scripts/release.sh <X.Y.Z> --push` prints the push command; the agent issues it.
The hook also refuses `reset --hard`, `clean -f*`, `branch -D`, `checkout .` / `restore .`, forced
`git add`, and staging `.creds/` or `.venv/` paths. A refusal is a guardrail: ask, do not route around it.

Merges: a run merges only through `at pr merge <PR-URL> --task <ID>` (a subagent adds `--no-ask`; the
parent session merges what a rule asks about). Hub PRs merge with no grant. A code PR needs its gates and,
under an `ask` rule (the default), the owner's merge grant or a plain yes; a `deny` rule beats a grant. Else it waits
as `Merge pending:` (never `PARKED:`) and the work stacks on its branch; see
`references/autonomy-levels.md`, Merges. In an armed run or a supervised session the hook denies a raw
`gh pr merge` or `gh api` merge call.

If asked to prepare a push-ready commit, make sure the local commit message already follows the format
above.

## Syncing a branch with its base

A branch that fell behind its base gets a merge of the base (never a rebase of pushed history). The proof
scales with what the merge could have broken, so measure that first:

1. Merge, list the conflicted files, and list the overlap: files the base changed since the merge base that
   the branch also changed (`git diff --name-only <merge-base> <base>` against
   `git diff --name-only <merge-base> <branch-tip>`).
2. **No overlap, and every conflict is mechanical** (a version file, a changelog, adjacent imports, a
   lockfile regenerated by its tool): resolve, run the tests of the resolved files and the repo's fast
   check, commit and push under the push rules. No full suite and no new peer review: the branch's code
   is the code that was already reviewed, and the base's code was reviewed on its own PR.
3. **Overlap, or a conflict in behaviour**: resolve only what both sides make clear, run the tests of the
   overlapping files, then the full gate the branch needed before its first push. A conflict whose right
   result is not clear from the two sides goes to the owner with the hunk and both sides.

Report the conflict list and the resolution as soon as the merge commit exists; the proof follows as its
own step (`agents-core:subagent-protocol`, Long jobs).

## Squashing

Once a task is fully implemented, validated, and reviewed, its own phase/review commits may be squashed
into a single final task commit. Route that cleanup through the `agents-core:squash-workspace-commits` skill: audit
first, squash only safely identifiable task commits, preserve the important commit-message details, and
never rewrite pushed/shared history without explicit user approval.

## Autonomy ladder

Autonomy levels cap how far an agent loop may proceed without asking again, layered on top of the
branch/work-mode rules above. Default is **L1**. See `references/autonomy-levels.md` for the full
ladder (L0 read-only inspection through L3 draft-PR validation), the merge rules, the explicit exclusions (deploy,
release, force-push, history rewrite, mark-ready-for-review), and the resolution precedence when repo,
task, and user autonomy signals conflict.

## Quality bar

- Branch/work-mode decisions are recorded before edits, not assumed.
- Commits are conventional, sliced, and carry a What changed / Why / Checks body.
- No force-op or history rewrite is attempted, and no push or merge goes past a `PARKED:` or `BLOCKED:` answer.
- Squashes go through `agents-core:squash-workspace-commits`; ad hoc history rewrites do not.
