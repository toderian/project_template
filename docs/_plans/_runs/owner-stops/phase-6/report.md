## Status: DONE_WITH_CONCERNS

All four boxes are implemented as amended by your two corrections and the addendum. Nothing is committed. Paths below are under `<p6 lane>`.

## Test plan

| Behaviour | Layer | Tests |
|---|---|---|
| Ruling add/list, refusals, later ruling wins | CLI | `scripts/tests/test_rulings.py` (8) |
| Permission retirement, ask/allow warning | CLI | `test-at.sh` block at :3139 |
| Contract drift, statusline | CLI | same block |

## What changed, per criterion

1. **Rulings** (`lib/rulings.py`, new; `lib/at.py:2548`, `:2739`)
   - I created `.agents/rulings.md` because nothing existing fits. The supervisor's `instructions.md` (`sup_state.py:556`) is per machine profile. `Ruling:` lines live in one run's `state.md`.
   - `--quote` is required. `release`, `deploy`, `data-loss`, `credentials` and `merge` are refused.
   - Line: `- <date> [<class>] <text> (from: <task|chat>) — owner: "<quote>"`. The origin sits inside the text part, so the fixed format holds.
   - A later ruling of a class wins and `list` shows both. A duplicate is refused only against the latest of its class.
2. **Settings** (`at.py:366-385`, `:474`, `:920`; `seed/settings.json`)
   - The `--force*` deny is retired and replaced on the merge path, so `at init` and `at addon enable` both get it.
   - **`at pr merge:*` and `at pr stack:*` are not removed.** No seed ever shipped them in `ask` (checked every commit of the seed file). `at doctor` warns and `at init` keeps them.
   - `allowProtectedPush` was in `ask` from `04fa803` (1.6.0) to `167f005` (1.21.0), removed in `9823950` (1.24.1). Its retirement already existed.
   - Covered: bare `--force` and `-f`, before or after the remote. Not covered: `git -C x push`, `+refspec`, clusters like `-uf` after the remote. The hook remains the guard.
3. **Contract drift** (`at.py:757-815`, `:868`): one WARN per missing bullet with its exact text, and one per contradicting line with file:line. Nothing is written.
4. **Statusline** (`at.py:510-526`, `:825`)
   - An older template copy is one whose sha256 (CRLF normalised) is among the 6 hashes from the seed file's history.
   - `at doctor` warns on it and `at init` refreshes it.
   - A file matching no hash is never written. `at doctor` warns only if it lacks `run-guard status --line`.
   - The seed script is unchanged.

**`at update` before this change:** it wrote nothing in a downstream repository. It only updated machine plugins and told the user to run `at doctor`. It still does; a test proves it.

**Reverted from the original brief:** `at ruling match`. The `at update` edits never reached the code.

## Checks

- `python3 scripts/tests/test_rulings.py`: exit 0, 8 tests. Before implementation it had 7 failures.
- `bash scripts/tests/test-at.sh` (job `p6-test-at`): exit 0, 878 passed, 0 failed. Some existing migrate cases print SKIP because they have no clone source.
- `python3 scripts/build.py --check`: exit 0.

`git diff --stat`: `at.py` +157, `settings.json` 7, `run-all.sh` +1, `test-at.sh` +94. Untracked: `rulings.py` (85 lines), `test_rulings.py` (84).

## Needed outside my fence

- `seed/AGENTS.md`: the drift check needs no markers.
- P8 and the setup-project skill:
  - Tell the adopter to paste the reported bullets and let the owner remove contradicting lines.
  - Call `at ruling add --quote … [--task ID]`; there is no `match`.
- `seed/gitattributes.block`: consider `.agents/rulings.md merge=union`. Without it, two branches appending conflict.
- Plan text: update the P6 boxes and the Interfaces row.

## CHANGELOG draft

- `at ruling add|list` records the owner's standing answers in `.agents/rulings.md`.
- The seed force-push deny no longer matches `--force-with-lease`; `at init` replaces the old rule.
- `at doctor` reports missing contract bullets, contradicting lines, and `ask` rules that the seed allows.
- `at init` refreshes an unedited older statusline; `at doctor` warns on a customised one without the run row.

## Guesses

- `--task` is optional and defaults to `chat`.
- A bullet is searched only within the downstream section. A missing section gives one WARN.
- Contradictions are reported in any `AGENTS.md`; missing bullets only in seeded ones.
- "human action" near "push" means within 80 characters, including a wrap onto the next line.

## Summary: rulings store, force-deny replacement, drift and statusline reporting
## Concerns:
- A reworded downstream bullet counts as missing. Pasting the seed's "Default autonomy is **L1**" beside an owner's L2 line would contradict it. P8 rewording a bullet's first six words has the same effect.
- The measured `at pr merge` / `stack` prompts now need the owner to remove those rules after the warning.
- Every existing repository will show 6 missing deny rules until `at init` runs.
- P1 evidence: `block-dangerous-git.sh` refused my file-writing heredoc because the test source mentioned importing `at`. I used the editor tools and replaced that import with a hash grep.
- I edited files while an early test run was still going; I discarded that result and reran.
## Files changed: `plugins/agents-core/lib/at.py`, `plugins/agents-core/lib/rulings.py`, `plugins/agents-core/seed/settings.json`, `scripts/tests/test-at.sh`, `scripts/tests/test_rulings.py`, `scripts/tests/run-all.sh`
## Not checked: `run-all.sh` (as instructed). The new deny patterns were checked against the Claude Code permissions docs, not in a live session.

Report: <integration checkout>/docs/_plans/_runs/owner-stops/phase-6/report.md
