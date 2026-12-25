# Size — phase 6 (BASE 382ae54 + phase 2, 3 and 4 diffs → phase worktree)

Measured by hand (`git diff --numstat`), `CHANGELOG.md` and `README.md` only; `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Added / removed | Net | Kind |
|---|---|---|---|---|---|
| CHANGELOG.md | 1522 | 1541 | +19 / −0 | +19 | docs |
| README.md | 330 | 331 | +1 / −0 | +1 | docs |

Total: +20 / −0, 2 files. Code net +0 (0 files). Test net +0 (0 files). Docs net +20 (2 files). Fixture net +0 (0 files).
Flagged: none

Brief estimate: about 20 lines of CHANGELOG and 1 line of README.

`phase-5/diff.patch` (as first packaged, `phase-5/pre-fix-1.patch`) touches neither file, so it is not part of this base. The other files of the phase worktree were changing under the phase 5 fix round and were not diffed.

## Apply proof

On a clean temporary worktree at 382ae54 with the phase 2, 3 and 4 patches applied: `git apply --check phase-6/diff.patch` passed; after applying it, `cmp` found `CHANGELOG.md` and `README.md` identical to the phase worktree's.

## After fix round 1

`diff.patch` is now the final phase 6 patch: `CHANGELOG.md` +20 / −0, `README.md` +1 / −0 (`pre-fix-1.patch` is the reviewed state; `fix-1.patch` is +3 / −2, `CHANGELOG.md` only). It replaces the figures and the apply proof above.

## Proof for the whole stack

On a clean temporary worktree at 382ae54:

```
for n in 2 3 4 5 6; do git apply --index docs/_plans/_runs/context-growth/phase-$n/diff.patch; done
git write-tree   # tree P
git diff --quiet <tree P> <tree of the code worktree> -- . ':(exclude)docs/_plans'
diff -rq --exclude=.git --exclude=_plans --exclude=__pycache__ <temporary worktree> <code worktree>
```

Result: all five patches applied; `git diff --quiet` exit 0; `diff -r` reported no difference. Identical for every file outside `docs/_plans/`.
