Status: DONE (commit step left for the worker)

Files changed:
- `plugins/agents-core/skills/execute-plan/SKILL.md`: +4 −0. I added a paragraph at the end of §8 telling the coordinator to commit late reports (`final/release.md`) and `RUN/replies/` files as `docs: record the <X.Y.Z> release` before a release.
- No generated files were touched, so I did not run `build.py`.

Scoped check:
- `python3 scripts/build.py --check` printed `build: ok`.
- The file is 338 lines, under the 500 limit.

Done when:
- Closeout text says to commit late reports and `RUN/replies/` files before a release: met.
- Size limit of at most +4 lines: met.
- `git status --porcelain` empty: not met yet. It needs the commit step below.

Steps left for the worker:
- Add the plan's two untracked files: `docs/_plans/_runs/push-yes-and-context-followups/final/release.md` and `.../replies/abe1b051404beae68-1.md`.
- `.../replies/abe1b051404beae68-2.md` is also untracked and the plan does not name it. The tree stays dirty unless it is committed too, and the new closeout rule covers it. I suggest adding it.
- Commit those files with the `SKILL.md` change, or in a separate commit.

Report: docs/_plans/_runs/template-run-friction/phase-1/report.md (not written; reports/ is off-limits and my reply is the report)