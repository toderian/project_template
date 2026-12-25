# Size — phase 1 fix 1 (pre-fix-1.patch snapshot → working tree)

Measured by hand (`git diff --numstat` between the two trees); `at task size` needs a run under `docs/tasks_manager`.

| File | Before | After | Added | Removed | Net | Kind |
|---|---|---|---|---|---|---|
| plugins/agents-core/lib/context_profile.py | 282 | 306 | 48 | 24 | +24 | code |
| scripts/tests/test_context_profile.py | 174 | 211 | 40 | 3 | +37 | test |

Total: +88 / −27, 2 files. Code net +24 (1 file). Test net +37 (1 file). Docs net +0. Fixture net +0.
Flagged: context_profile.py +24 — a fix round grew the module; the reason claimed in report.md is a quoted-word reader replacing `PREAMBLE` (item 4) and block weighing for images (items 5, 6).
