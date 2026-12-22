# Architecture review brief (peer)

Read-only review of the plan `docs/_plans/owner-stops.md` in this checkout (branch `feat/owner-stops`, base
`6b7dd61`, release 1.37.0). Read `AGENTS.md` and `README.md` first for the layout and the repository rules.

The plan removes stops in owner-authorised agent runs: agents in repositories that install these plugins end a
turn waiting for the owner, or make the owner type a command, for things the owner already allowed. The plan's
"Why" table lists the measured findings and the suspected cause of each in this repository. Eight phases run as
parallel lanes in separate worktrees.

Score the plan on five axes (assumption audit, scope creep, existing solutions, minimalism, uncertainty) and
give a verdict: PROCEED, REVISE or BLOCKED. Check against the code at HEAD:

1. Each "Cause" cell: does the cited file behave that way in 1.37.0, or is the item already fixed (see
   `CHANGELOG.md`, 1.31.0 to 1.37.0)? Name rows that are solved or mis-attributed.
2. Each new command in the "Interfaces" table: is there an existing command, flag or module that already does
   it or should be extended instead (`plugins/agents-core/lib/pr_merge.py`, `lease.py`, `grants.py`,
   `run_watch.py`, the subcommands of `at.py`, `hooks/lib/run-open.sh`)?
3. Safety. The plan loosens guards: force-with-lease under a `force-own` rule that defaults to allow; resolving
   a variable used as a command word; a guard release the agent may call; review gates that open by themselves;
   retired `ask` rules removed from a repository's settings; a headless restart on handoff. For each, state the
   worst realistic misuse and whether the acceptance criteria keep a deny test for it. Say which you would
   narrow and how.
4. Lane independence: do the "Files:" fences let P3 to P8 run in parallel? Name files two lanes would both
   rewrite heavily.
5. Minimalism: which criteria can be dropped or merged without losing a measured finding? Which phase is too
   large to review as one diff?
6. Anything an implementer would have to guess: unclear contracts, missing exit codes, missing file formats.

Reply with the report itself: `## Status: DONE | DONE_WITH_CONCERNS | BLOCKED`, `## Verdict: PROCEED | REVISE |
BLOCKED`, a score table, then blocking findings and non-blocking findings, each with file:line evidence and a
concrete plan edit. Under 900 words.
