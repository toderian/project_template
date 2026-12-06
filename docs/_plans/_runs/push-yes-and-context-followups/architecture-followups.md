# Architecture review advisories (A1-A12), grouped by phase

Source: `architecture-review.md`. One line each; path:line from the review.

## P1
- A1 exact ref match token for token, only a leading `v` normalised, strip trailing `,.!`; tests that "yes push 1.2" and "yes push maste" release nothing (`plugins/agents-core/lib/grants.py:349`).
- A2 merge caller passes no refs and gets only the short path; word `additionalContext` to fit a merge; one test with a marked merge entry (`plugins/agents-core/lib/pr_merge.py:343`).
- A3 delete the entry when the prompt starts with no, don't, stop or wait; delete expired entries so the fast path skips python (`plugins/agents-core/lib/grants.py:347-348`, `plugins/agents-core/hooks/owner-grant.sh:27`).
- A4 a new CLI subcommand in the grants module must join the fence regex (`plugins/agents-core/hooks/block-dangerous-git.sh:509`).

## P2
- none.

## P3
- A9 Codex keeps today's behaviour (no `agent_id` contract); an unarmed session keeps today's save-and-shorten for role cards (`scripts/build.py:77-78`, `plugins/agents-core/hooks/require-subagent-status.sh:25-36,88`).
- A10 name the save path for a reply without `Report:` (e.g. `<run dir>/replies/<agent_id>-<n>.md`), which run wins when the marker names several, and that files land in the tracked `_runs/` tree (`plugins/agents-core/hooks/require-subagent-status.sh:77`).
- A11 P2 and P3 both append to `test-hooks.sh` in wave 2: expect a merge conflict (`plugins/agents-core/hooks/tests/test-hooks.sh`).

## P4
- A5 widen the pre-gate trigger to `at task phase start`; it also needs `.ctx` first; extend tests (`plugins/agents-core/hooks/context-guard.sh:22,51,54`, `plugins/agents-core/hooks/tests/test-hooks.sh:1987-2031`, `plugins/agents-core/skills/execute-plan/SKILL.md:182`).
- A6 add `reviewing` to the in-flight row set for plain plans (`plugins/agents-core/skills/execute-plan/references/run-state.md:93`).
- A7 Shape omits `hooks.json` and `at.py`; say how Claude Code differs from Codex; an explicit `git config agents.contextBudget` still wins (`plugins/agents-core/lib/at.py:1692-1693`).
- A8 path is `plugins/agents-core/lib/context_doctor.py:22-24` (plan corrected in P0).

## Whole plan
- A11b the release step has no owner for the hand-dated CHANGELOG 1.29.0 heading (`CHANGELOG.md`, `phase-0/../worker-setup.md`).
- A12 spike: retry `updatedToolOutput` with the Agent tool's full native output shape; P0's string and partial-object tests may have been ignored for shape (`phase-0/report.md`, spike section). P0's "no" is not final.
