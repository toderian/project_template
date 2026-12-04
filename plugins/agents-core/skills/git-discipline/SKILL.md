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

An agent may push a feature branch and open a PR (`gh pr create`) when the user asks or the effective
autonomy level allows it. The `block-dangerous-git` hook enforces the rest at every autonomy level:

- Force push (`-f`, `--force*`, `+refspec`) is always refused.
- A push that reaches a protected branch is refused. Protected by default: `main`, `master`,
  `develop`; a repo overrides the list with `git config agents.protectedBranches "main release/*"`.
  A push whose target the hook cannot resolve (bare `git push` after `cd`, `--all`, `--mirror`,
  `push.default=matching`) is refused the same way; name the remote and branch instead.
- The hook also refuses `reset --hard`, `clean -f*`, `branch -D`, `checkout .` / `restore .`, forced
  `git add`, and staging `.creds/` or `.venv/` paths.

An agent never pushes a protected branch, and the hook takes no override for one: under a bypass
permission mode no harness prompt would stop an override the agent added itself. Instead:

1. Ask the owner in chat, naming the branch and the commits, and stop.
2. The owner pushes it themselves, or, for a release, types the line `release push <X.Y.Z>`. That line is
   recorded as a grant for that version alone, and a release command that checks it pushes the branch
   and the tag in one atomic push, then ends the grant. In the agents-template repo the command is
   `scripts/release.sh <X.Y.Z> --push`.

A refusal is a guardrail: ask, do not route around it.

Merges: a run merges only through `at pr merge <PR-URL> --task <ID>` (hub PRs merge with no grant; a
code PR needs the owner's merge grant and its gates, else it waits as `Merge pending:` and the work
stacks on its branch; see `references/autonomy-levels.md`, Merges). In an armed run or a supervised
session the hook denies a raw `gh pr merge` or `gh api` merge call. Outside a run, `gh pr merge` lands
on a protected branch: ask in chat first; the seed `ask` rule prompts again.

If asked to prepare a push-ready commit, make sure the local commit message already follows the format
above.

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
- No force-op or history rewrite is attempted, and no agent push reaches a protected branch except a
  release command under the owner's `release push <X.Y.Z>` grant.
- Squashes go through `agents-core:squash-workspace-commits`; ad hoc history rewrites do not.
