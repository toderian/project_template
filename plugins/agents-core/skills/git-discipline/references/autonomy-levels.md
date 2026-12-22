# Autonomy Levels

## Purpose

Autonomy levels define how far an agent loop may proceed without asking again. They are a permission
ceiling layered on top of existing safety, branch, repo, task, and runtime rules. They do not replace
`Work mode`, branch resolution, sandboxing, approval policy, connector authorization, or explicit user
instructions.

Default for an owner-started run (the owner asked in chat to execute, implement, continue or ship a task or
plan): **L3**. A lower level applies only when the task's `Autonomy` field, the repo's `Autonomy max` or the owner's own
words set it.
Outside such a run, an ad hoc request stays as asked.

## Levels

| Level | Name | Allowed Stop Point | Examples |
|-------|------|--------------------|----------|
| L0 | Read-only inspection | Report findings only | audits, code review, research, impact analysis |
| L1 | Local development | Local edits, checks, and local commits in an approved workflow | implement a task, run tests, update docs, commit phase slices |
| L2 | Branch update and CI repair | L1 plus push/update the approved branch and repair CI for that branch | push a task branch, inspect failing checks, commit CI fixes |
| L3 | Pull request | L2 plus open/update the pull request and mark it ready once the ship checklist passes | `at pr ready`, update PR body, wait for checks, report status |

## Explicit Exclusions

No autonomy level in this convention authorizes:

- merge, except the two rules in [Merges](#merges)
- deploy
- release or publish packages
- force-push, history rewrite, or destructive branch cleanup
- broad connector writes outside the named workflow
- writing or exposing secrets
- bypassing runtime sandbox, approval, hook, or managed-policy restrictions

These actions require explicit user instruction at the time of action, and some may still be blocked by
runtime policy or project rules.

## Merges

Merges sit outside the ladder. A run merges only through `at pr merge <PR-URL> --task <ID>`, which holds
the gates; in an armed run or a supervised session the Bash hook denies a raw `gh pr merge` or a `gh api`
merge call.

- **Hub PRs:** the run opens the hub PR, merges it on the remote and deletes the remote branch, at
  every level and with no grant. Never ask about one. A hub PR is a PR of the repo the owner marked
  (`! at grant hub <path>` records its host/owner/name), or a PR of a ledger repo whose code lives
  elsewhere that touches only `docs/` or `.config/` and at least one file under `docs/tasks_manager/`;
  anything else is a code PR. A fork PR never merges. A refused hub PR is fixed and retried, never
  handed to the owner. Mark only a repo that holds no code: every PR of a marked repo merges without
  a grant, and `at grant hub` warns when the repo tracks files outside `docs/` and `.config/`.
- **Code-repo PRs:** under an `ask` rule (the default) a merge needs the owner's merge grant for the
  task or its pack (`allow merge <ID>` typed alone, or `! at grant merge <ID>`) or the owner's plain yes;
  a `deny` rule beats a grant. `at pr merge` then checks the repo, the `PR:` line, green CI, the review stamp and
  a passed verify.
- **Without the grant or yes, or with a failed gate,** the PR waits for the owner as a `Merge pending:` line
  and the owner is notified once. That never stops the run: work that needs the PR continues on its
  branch (`at pr stack <PR-URL> --branch <next> --task <ID>`), and its own PR uses that branch as base.

## Level Details

### L0: Read-Only Inspection

L0 may read the repo, inspect local generated outputs, query allowed read-only tools, and produce a
report. It must not edit files, stage changes, commit, push, open PRs, modify tickets, update docs in
external systems, or write connector state.

Use L0 for audits, reviews, triage reports, research summaries, and impact assessments.

### L1: Local Development

L1 may perform local implementation inside an approved workflow:

- edit files in the allowed repo/workspace
- run relevant checks
- iterate on failures
- update local task, plan, or docs state
- create local commits when the workflow authorizes commits

L1 stops before pushing, opening PRs, or writing to external project systems unless the user asks
for that action.

### L2: Branch Update and CI Repair

L2 includes L1 and may push the branch allowed by the repo's effective `Work mode`, without rewriting
history, where runtime permissions allow the network operations. The owner's git rules decide each push at
L2 and above (`agents-core:git-discipline`, Push discipline); nothing else is needed.

L2 may inspect CI status and repair failing checks for that same approved branch. It must not open a
new PR unless L3 is effective. It must not push to a different branch just because CI would be easier
to repair there.

### L3: Pull Request

L3 includes L2 and opens or updates the pull request for the work branch. It may update the PR body, link
relevant task/docs context, inspect checks and report status. It marks the PR ready for review once the ship
checklist passes (`at pr ready --task <ID>`, run by a worker).

L3 stops before a merge outside [Merges](#merges), deploy, release, broad reviewer assignment, or branch
protection changes.

## Resolution Precedence

Resolve the effective autonomy before edits or external actions.

Strictest rule wins, in this order:

1. Hard safety rules and runtime permissions: system/developer instructions, sandbox, approval policy,
   hooks, managed configuration, secret rules, and connector authorization.
2. Repo `Work mode`: determines whether writes are allowed and where work happens.
3. Branch resolution: determines the exact branch, if any, that can be edited, pushed, or used for a
   PR.
4. Task `Autonomy` and the owner's own words: the requested level; without them, the default.
5. Repo `Autonomy max` (`.config/repos.project.md`, default L3): caps that level, pull request creation
   included, and a task row may not request more (`at repos-check`). It grants no push: at L2 and above the
   git rules alone decide each one.

A level never overrides a stricter work mode, branch rule, safety rule or runtime permission.

## Relationship To Work Mode

`Work mode` answers **where and how work happens**:

- default branch
- same branch
- task branch
- read-only
- ask

Autonomy answers **how far the loop may proceed**:

- report only
- local edit/test/commit
- push/repair CI on the approved branch
- open the pull request and mark it ready

Examples:

- `Work mode: read-only`, `Autonomy max: L3` is still read-only. Work mode is stricter.
- `Work mode: task-branch`, `Autonomy max: L2` may push only the resolved task branch.
- `Work mode: default-branch`, task `Autonomy: L1` commits locally on the default branch and stops
  before push.
- `Work mode: ask`, any autonomy level, requires asking before edits or branch changes.

## Metadata

Repo registry row, new optional shape:

```md
| Repo | Required | Role | Default branch | Integration branch | Work mode | Autonomy max | Areas | Notes |
|------|----------|------|----------------|--------------------|-----------|--------------|-------|-------|
| project-template | yes | Agent template | master | master | default-branch | L3 | global | Work directly on default branch |
```

The older 8-column shape without `Autonomy max` remains valid and defaults to L3.

Task metadata row, optional:

```md
| Autonomy | L0 |
```

Omit the row to take the default. Use a lower value to hold a task back; a value above the repo max needs
the owner to raise the max.

## Logging

Before implementation, external writes, pushes, CI repair, or PR work, record:

- repo work mode
- resolved branch
- repo autonomy max
- task/user autonomy request
- effective autonomy
- any stricter runtime or safety limit that reduces the effective level

For task files, record this in `## Execution log`. For durable plans, record it in the plan execution
log. For ad hoc work, state it in the agent response before proceeding to external actions.
