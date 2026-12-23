# Repo scope, branch policy and autonomy (step 2)

Single repo, on its default branch, no `Repos` row: record `work_mode: default-branch`,
`autonomy: L3` (lower only as the task's `Autonomy`, the repo's `Autonomy max` or the owner's words set) and move on. Otherwise:

1. If `.config/repos.project.md` exists, read it and run `at repos-check`; a `Repos` row names the
   execution scope, and `at repos-check --local` validates `.local/repos.map` before another checkout
   is edited.
2. Record each repo's `Default branch`, `Integration branch` and `Work mode` in the execution log,
   and the effective autonomy (repo `Autonomy max`, task `Autonomy`, the owner's words, runtime limits) per the
   `agents-core:git-discipline` skill (references/autonomy-levels.md).

3. Account for every required repo of the task's area before the first implementer starts. `at run-guard arm`
   prints the ones the task does not mention. Dispatch a worker to read what a user of the change sees there
   (error codes and texts, labels, forms, API calls). A repo with something to change joins `Repos` with its own
   phase, in this run; the others go in the `Unchanged repos` row with the path that was read. "The API is
   unchanged" is not evidence about the texts. A later change of behaviour repeats the check.

Branch behavior by `Work mode`: `default-branch` commits on the configured default branch (ask if
the checkout is elsewhere); `same-branch` stays put; `task-branch` resolves the name automatically
under the branch policy above; `read-only` stops before writes. In `ask` mode, resolve only an
outstanding choice of checkout or base. Record the selected name and proceed when naming is the
only decision. Without a registry, stay on the current branch if it is the default one and ask
otherwise. Never create a branch merely because this skill will commit.

Autonomy: `L0` is read-only (stop before edits); `L1` allows local edits, checks and commits; `L2`
adds push and CI repair on the allowed branch; `L3`, the default, adds the pull request, ready once
`at pr ready` passes. At L2 and above the git rules decide each push. No level authorizes a merge outside `at pr merge`, a release or a deploy. Nor history rewrite, broad connector writes or
secret exposure. Merges
go only through `at pr merge <PR-URL> --task <ID>`: hub PRs merge with no grant; a code PR needs the
owner's merge grant, else it stays `Merge pending:` and work that needs it stacks on its branch
(`at pr stack`), never a stop. Record each PR you open as `PR: <url>` in `state.md`.
Before any later push, CI repair, PR or connector write, re-check and log that the effective level
permits it.
