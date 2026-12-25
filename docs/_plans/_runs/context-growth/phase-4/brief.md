# Brief — context-growth · phase 4 of 6: coordinator budget 170,000

Plan: `docs/_plans/context-growth.md` (this brief is your full context)
Report file: `docs/_plans/_runs/context-growth/phase-4/report.md`

## Goal

Move the armed Claude coordinator's budget from 110k to 170,000 tokens everywhere it is stated or tested.

## This phase

Phase 4 of 6. Its checklist is the whole scope of this dispatch: do not pull later phases forward.

## Phase 4: coordinator budget 170,000

Files: `plugins/agents-core/lib/context_doctor.py`, its tests, and every file that states the old number.

- [ ] `COORDINATOR_BUDGET = 170000`, with a comment that gives the reason from "Decisions".
- [ ] Every place that says 110k, 110,000 or 110000 for the coordinator says 170k: skills, references, hook
  comments, tests, the seed. `git config agents.contextBudget` still overrides it.
- [ ] A test shows a coordinator marker under budget at 169,999 and over it at 170,001.
- [ ] The transcript fixture in `plugins/agents-core/hooks/tests/test-hooks.sh` that stands for a session past the
  coordinator budget (120,000 tokens today) is raised above 170,000 in every case that uses it, and a case below
  170,000 shows no refusal, so every case still tests the limit.

Checks: the tests that cover `guard_budget` and `at run-guard context`; `python3 scripts/build.py --check`.

## Acceptance criteria this phase serves

- [ ] A4. A coordinator-armed Claude run is past its budget at 170,000 tokens, not at 110,000, and every skill,
  reference, hook comment, test and seed line that names the number says the same.
- [ ] A6. `bash scripts/tests/run-all.sh` passes and `python3 scripts/build.py --check` reports nothing to
  generate.
- [ ] A7. No committed file breaks the rule at the top of this plan.
  Check: before each commit and in the final round the execution worker searches the diff for the terms the
  coordinator passes in its dispatch prompt (downstream repository names, private tool names, session ids,
  session-specific paths). The terms are never written to a file in this repository.

Rule for every file this run writes or commits (plan, briefs, reports, reviews, tests, fixtures): no downstream
repository name, no session id, no transcript text, no private tool name. This repository is public.

## Scope fence

May edit:

1. `plugins/agents-core/lib/context_doctor.py`
2. `plugins/agents-core/hooks/tests/test-hooks.sh`
3. `plugins/agents-core/skills/execute-plan/SKILL.md`
4. `plugins/agents-core/skills/execute-plan/references/context-budget.md`
5. `scripts/build.py` (one comment)

Must not touch: every hook script outside `hooks/tests/`, `plugins/agents-core/lib/sup_watch.py` and `sup_state.py` (their 150000 is the supervised-worker budget), `CONTEXT_BUDGET = 150000`, `CHANGELOG.md` (line 330 is history; phase 6 writes the new entry), `docs/`.

## Every place that states the coordinator budget (phase 2 tree)

Search: `grep -rnE "110 ?k|110,000|110_000|110000|120000|120010|ctx-110" plugins scripts README.md`

| Place | What it says |
|---|---|
| `plugins/agents-core/lib/context_doctor.py:10` | `COORDINATOR_BUDGET = 110000` and its comment |
| `plugins/agents-core/skills/execute-plan/SKILL.md:142` | `~110k for the armed coordinator` |
| `plugins/agents-core/skills/execute-plan/references/context-budget.md:3` | `a budget of about 110k` (lines 3-4 also give the restart figures) |
| `plugins/agents-core/skills/execute-plan/references/context-budget.md:6` | `110k for the coordinator` |
| `scripts/build.py:89` | comment `the 110k coordinator budget` |
| `plugins/agents-core/hooks/tests/test-hooks.sh:2489` | comment |
| `.../test-hooks.sh:2491` | `usage_line 120000 > "${WORKDIR}/ctx-110.jsonl"` |
| `.../test-hooks.sh:2499-2500`, `2503` | case labels `over 110k` / `under 110k`; expected text `${CTX_TEXT/200010/120010}` (again in the implementer-dispatch case below) |
| `.../test-hooks.sh:2500-2520` | every later use of `ctx-110.jsonl`: agent dispatch, reviewer, fixing row, no coordinator line, Codex |

No hook script, the seed, README or any lib file other than `context_doctor.py` states the number. `at.py` names only the constant (`grep -n COORDINATOR_BUDGET plugins/agents-core/lib/at.py`).

Generated files: none of the files above is generated. `plugins/agents-core/hooks/hooks.codex.json` is rewritten by `scripts/build.py` but holds no number; `build.py --check` must stay clean.

Other facts:

- `guard_budget` (`context_doctor.py:16-27`) returns the coordinator value only when `git config agents.contextBudget` is unset; do not change that order. The hook refuses only when context is strictly above the budget (`at.py`, `_run_guard_context`: `ctx <= budget` passes).
- `usage_line N` (`test-hooks.sh:2365`) yields a context of N + 10 (`input_tokens` 10). So 169,999 is `usage_line 169989` and 170,001 is `usage_line 169991`.
- `ctx-big.jsonl` is 200,010 and `ctx-small.jsonl` 1,010 (line 2366): both stay on the right side of 170,000.
- Without the raise, the cases "no coordinator line" and "Codex" would pass while testing nothing: they expect `rc=0`, so their fixture must be above 170,000 too.
- The `CONTEXT_BUDGET` cases in `scripts/tests/test-at.sh` (near lines 590-665) use no coordinator line and do not change.
- Reason for the comment (plan, "Decisions"): the restart base (65k to 90k) plus two phases (about 45k each).

## Test first

1. In `test-hooks.sh` raise the fixture to 180000 (expected text 180010; rename `ctx-110.jsonl` to a name without the old number) and add the two boundary cases with the armed coordinator marker: 169,999 gives `rc=0`, 170,001 is refused.
2. The suite is heavy, so see the failure with this probe instead, run from the worktree root before the change and again after it. Record both outputs.

```bash
W="$PWD"; T=$(mktemp -d); git -C "$T" init -q; mkdir "$T/g"
printf 'state\t%s/state.md\nmeta\tcoordinator\ton\n' "$T" > "$T/g/probe"
for n in 169989 169991; do
  printf '{"type":"assistant","message":{"id":"m1","model":"x","usage":{"input_tokens":10,"cache_creation_input_tokens":0,"cache_read_input_tokens":%s}}}\n' "$n" > "$T/t.jsonl"
  (cd "$T" && PYTHONDONTWRITEBYTECODE=1 AGENTS_RUN_GUARD_DIR="$T/g" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    "$W/plugins/agents-core/bin/at" run-guard context --session probe --transcript "$T/t.jsonl"); echo "$n exit=$?"
done; rm -rf "$T"
```

Before the change both exit 1 (verified). After it: 169989 exits 0, 169991 exits 1 and prints 170001.

## Checks

Run yourself:

- the probe above
- `bash -n plugins/agents-core/hooks/tests/test-hooks.sh`
- `python3 scripts/tests/test_codex_compat.py`
- `python3 scripts/build.py --check`
- `wc -m plugins/agents-core/skills/execute-plan/SKILL.md` (at most 18,000; 16969 before)

Deferred checks (do not run them: list them under `## Deferred checks` in the report; the execution worker runs them):

- `bash plugins/agents-core/hooks/tests/test-hooks.sh`
- `bash scripts/tests/run-all.sh`
- `bash scripts/tests/test-at.sh`

## Working rules

- Work only in the phase worktree whose root the dispatch message gives. Do not commit and do not stage; `git add -N` new files.
- BASE is the HEAD of that worktree at dispatch. It is expected to hold phase 1 and the earlier phases; run `git log --oneline -8` and report if it does not.
- Write the report to `docs/_plans/_runs/context-growth/phase-4/report.md` in the main checkout (the dispatch message gives its root), not in the phase worktree. That file is your only write outside the worktree.
- Repo-relative paths only in every file you write: never an absolute worktree path, a system temporary path, a session id or the name of another repository. The repository is public (rule A7 of the plan).
- Do not spawn subagents. Do not read AGENTS.md or CLAUDE.md.
- Do not edit outside the scope fence; report NEEDS_CONTEXT instead.
- One module or question per thread. Write findings to the report as you go. Past about 150k context, save progress and return `## Status: DONE_WITH_CONCERNS` with the saved path.

Delete: none.
Size: runtime 1 line and its comment; tests about 10 added lines.
Risk: a fixture left below the new budget makes its case pass without testing anything.

## Report contract

- Write `## Test plan` first in your report, before code: one row per behaviour in this phase's checklist, the single lowest layer that proves it, the test name(s). A test outside the plan needs a one-line reason; list each fixture with its expected size, and a fixture of 500 lines or more needs a reason.
- The report holds the `## Status:` block, files changed, every check you ran with its result, and a `## Deferred checks` list with the exact commands.
- A prompt naming `Report path:`: write the report there and reply in at most 15 lines, ending with the `## Status:` block (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`).

## Open

- The plan says hook comments and the seed state the number; neither does. The only comments are `scripts/build.py:89` and the one in `test-hooks.sh`.
- The plan's reason uses a restart base of 65k to 90k; `context_doctor.py:10`, `context-budget.md:3-4` and `execute-plan/SKILL.md` ("a compaction restarts at 70k to 88k") give the measured restart figures. Use the plan's reason in the constant's comment and leave the measured figures in the skill text.
- `README.md` (near line 218, `grep -n "checkout window disables" README.md`) says a positive `autoCompactWindow` disables the budget for both clients, which omits the coordinator exception. It states no number, so it is outside this phase; report it, do not edit it.
- The plan's checks name "the tests that cover `guard_budget`"; no test calls it directly. Coverage is `test-hooks.sh`, `test-at.sh` and `scripts/tests/test_task_report.py`.
