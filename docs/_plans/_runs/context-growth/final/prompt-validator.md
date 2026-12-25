Validate the acceptance criteria below by running the product.
Work only in the code root (the dispatch message gives its path). Do not read any plan, any run directory or any diff: nothing under `docs/_plans/`.
Acceptance criteria:
- [ ] A1. `at context` prints, for a Claude Code transcript: compactions by trigger, owner prompts per segment,
  the context right after a compaction, the largest sources of growth with their share, and the re-attached
  skills with any at the 20,000-character cut marked. With no transcript it exits 3 with one line on stderr.
- [ ] A2. No `SKILL.md` under `plugins/` is over 18,000 characters, and a check that `bash scripts/tests/run-all.sh`
  runs fails when one is.
- [ ] A3. After a compaction the run-guard reminder does not tell the agent to load `agents-core:execute-plan`
  while its text is in context.
- [ ] A4. A coordinator-armed Claude run is past its budget at 170,000 tokens, not at 110,000, and every skill,
  reference, hook comment, test and seed line that names the number says the same.
- [ ] A5. In an armed session and in a dispatch-first session, a subagent reply over the cap from any agent type
  is saved whole and the subagent is asked once for the short form ending `Saved: <path>`. A reply still over the
  cap on its second stop is saved whole before it passes. Sessions that are neither armed nor dispatch-first are
  handled as today.
- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.
Commands a user runs, from the code root: `at context [--transcript PATH | --session ID] [--segments] [--detail]` (the checkout's copy is under `plugins/agents-core/`), `at run-guard context`, `python3 scripts/build.py --check`. The hooks are under `plugins/agents-core/hooks/` and take their event as JSON on stdin.
Write probe scripts in a new temporary directory outside both roots and remove it when done. Point any state, guard or home directory a probe writes at that temporary directory. No command longer than 5 minutes; do not run `scripts/tests/run-all.sh` or the live tests. Mark a criterion you cannot run as `n/a: <why>`. Do not edit files in either root.
Your reply is the report (it is saved to docs/_plans/_runs/context-growth/final/validator.md): the ## Status / ## Verdict / ## Findings block first, each finding as a numbered line '[C|I|M] (diff|adjacent|pre-existing) path:line — one line', then ## Evidence; at most 40 lines. Repo-relative paths only; no name of another repository or project, no session id, no private tool name.
Report: docs/_plans/_runs/context-growth/final/validator.md
