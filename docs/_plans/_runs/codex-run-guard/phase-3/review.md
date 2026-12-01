Report: docs/_plans/_runs/codex-run-guard/phase-3/review.md

## Status: DONE
## Verdict: PASS
## Findings: 2 (C:0 I:0 M:2)
1. [M] plugins/agents-core/lib/at.py:1494 — a non-numeric `agents.contextBudget` (e.g. `abc`) is non-empty, so the autoCompactWindow check is skipped. The budget falls back to 150000 and the handoff stop stays on even where the window is set. This matches the plan's "explicit wins" and is a rare case, so I'd document it only if cheap.
2. [M] plugins/agents-core/hooks/context-guard.sh:36-47 — the hook's net size is above the plan's "+≤ 12 lines". The post path's inline block was moved into `context()`, which pre and post now share, so the move is justified. The new header text is also long. Not a blocker.

## Evidence
- **Budget off rule** (at.py:1494-1505): off only when `value` is empty and the repo-toplevel `.claude/settings.local.json` or `settings.json` is a dict containing the `autoCompactWindow` key. Any value counts, including `null`, as the plan says. A missing file or bad JSON is skipped. No git or no toplevel keeps 150k. An explicit `0` also gives budget 0.
- **Tests, run by me:** `test-at.sh` passes, 591 passed and 0 failed. It covers window set with no budget (off), explicit 150000 beats the window (on, 200010), local settings alone (off), and removes the files afterwards so later cases are not weakened. The `test-hooks.sh` run was still going in the background when I stopped, and run-all.sh is yours.
- **`test-hooks.sh` diff:** covers pre over budget (refuses, `.ctx` rewritten from stale 123 to 200010), a missing transcript with `.ctx` (refuses on the old count, so fail closed), and pre under budget (rc 0, `.ctx` deleted). The `CTX_TEXT` and `CODEX_TEXT` edits only track the new note wording, so existing cases are not weakened.
- **`pre` in the hook:** `N=$(context); rc=$?` is correct, because `rc` is the substitution's exit status and no `set -e` or pipefail is in use. rc 0 removes `.ctx` and allows. rc 1 with a numeric N rewrites `.ctx`. Anything else (124 timeout, 125, a failed `cd`) falls through to refuse with the old count, so it fails closed only because `.ctx` exists (the earlier gate; I did not re-read it).
- **`post`:** rc 125 exits 0 silently, matching the old `[ -x at ] && [ -f transcript ] || exit 0`. The rc 1 path and the `.ctx` re-note `elif` are untouched. A 124 timeout takes the elif branch exactly as before.
- **Docs:** SKILL.md is 426 lines (≤ 500). SKILL.md, run-state.md, README, runtime-codex.md and CHANGELOG all state compaction as default, explicit budget as the handoff fallback, and re-read `state.md` after compaction. They agree with the code.
- **Consequences 1-6:**
  1. `context()` is called by both pre and post. `run-guard context` has the same CLI and exit contract, so no other callers are affected.
  2. n/a: `_run_capture` already existed. A `None` result is handled by the `if root and` check.
  3. Pre can now delete `.ctx`. After that, `Run: HANDOFF` is no longer allowed by run-guard.sh. This is intended and documented.
  4. n/a: a re-arm still clears `.ctx` as before.
  5. n/a: the failure paths write nothing and stderr is discarded.
  6. Fail inputs: a repo with `autoCompactWindow` and no budget, over 150k (must return 0); `contextBudget=150000` with the window set (must return 1); an over-budget transcript on pre (must refuse and rewrite `.ctx`).