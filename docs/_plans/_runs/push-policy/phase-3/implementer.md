# P3 implementer deviations

- Ancestor PID found inside grants.py by walking ps for claude/codex, no --ancestor flag.
- Resume deny added new and narrow (segment starting with `codex ... resume`; `timeout 5 codex exec resume` slips through).
- One-use yes keyed `push|<resolved url or ->|<branch>` and `merge|<identity>|<base>`.
- Delete refused when remote default unresolved or equals target, when the deciding rule key equals the target, or target is main/master/develop (no scan of every exactly-named key).
- Hook never emits harness `ask`, always exit 2 with `PARKED:`.
- Release-phrase denial assertions deleted from test-hooks.sh and the `release push` section from test-release.sh.
- `protectedBranches` push tests replaced.
- REVIEW_REPO given an origin/HEAD ref.
- `at.cmd_grant` fence added.
- Residual: `at pr merge` in a subagent cannot be told from its parent, so a subagent can use the parent's yes on the merge path.
