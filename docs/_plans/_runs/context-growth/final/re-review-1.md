Status: DONE
Verdict: PASS

R1: closed. `plugins/agents-core/hooks/require-subagent-status.sh:57-62,75-82`
R2: closed. `plugins/agents-core/skills/execute-plan/references/final-steps.md:87`, reached from `plugins/agents-core/skills/execute-plan/SKILL.md:197`
R3 restart figure: closed. `plugins/agents-core/lib/context_doctor.py:10` says 70k to 88k, matching `execute-plan/SKILL.md:145` and `references/context-budget.md:4`. `README.md` and `CHANGELOG.md` state no restart figure. The patch changes no figure in `SKILL.md`; its only change there removes the hub PR sentence.
R3 marker `umask`: closed. `plugins/agents-core/hooks/require-subagent-status.sh:129,174`; case at `plugins/agents-core/hooks/tests/test-hooks.sh:1400`
Item 4, scope: the patch's 8 files all belong to R1, R2 or R3.

New findings: none.

Evidence:
- Detection: a main checkout, a subdirectory cwd and a submodule give equal git and common directories. A linked worktree, including one of a bare repository, gives different ones. A bare or non-repository cwd fails `--show-toplevel` and uses the guard directory. Armed runs return at line 70, before this check.
- Tests, by reading: without the repair, the three worktree cases (`test-hooks.sh:1346-1356`) would save and name the worktree path, and lose the file on removal. The marker case would see a 0755 directory.
- Text: `dispatch-details.md:79-81` and `CHANGELOG.md:33-34` match the code. `dispatch-first/SKILL.md:78-79` covers the thread's own result file, a separate rule from the hook's save path.
- Limit, not counted: a submodule inside a linked worktree still saves under that worktree, as before the repair.
- Not run by me: the repair report records 1784 passed and 3 failed in cases outside this change, under high load. The execution worker should run `bash plugins/agents-core/hooks/tests/test-hooks.sh` on a quiet machine and expect 0 failed.

Report: docs/_plans/_runs/context-growth/final/re-review-1.md