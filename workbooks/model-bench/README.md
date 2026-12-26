# model-bench

## Purpose

A small, rerunnable benchmark for headless coding agents. Use it before changing which model fills
a role in this template (implementer, reviewer), when adding a provider, or when refreshing
`docs/resources/models/model-matrix.md`. Each case is a throwaway repo, an exact brief and an
objective check. The runner records pass/fail, wall time, tokens, cost and, where the provider
exposes one, plan quota per case.

It is not a leaderboard: sixteen small cases, few runs each, regex scoring for reviews. Read `fp_lines` and
the final replies before trusting a number, and rerun a case to see variance.

## Depends on

None among workbooks. External tools:

- `bash`, `git`, `jq`, `python3` (stdlib only), `flock`, `timeout`, `column`.
- One CLI per provider you run: `claude` (Claude Code), `codex` (Codex CLI), or an OpenCode wrapper
  configured for Z.ai GLM (default binary name `oc-glm`, override with `OC_BIN`).
- A checkout of this repo for the repo cases (02, 03, 10, 11, 12). By default the repo that contains
  this workbook is used.

## Contents

- `scripts/run-bench.sh` - runs cases through one provider and prints a summary table.
- `scripts/run-lab.sh` - runs a job list (provider, model, effort, case, brief style) across
  providers in parallel, with slot limits and a stop on rate limits.
- `scripts/summarize-lab.py` - turns a lab results file into a per-run table, cost per passing run
  by model and effort, and a `.summary.json`.
- `scripts/rescore-case12.py` - second pass for case 12 that separates legitimate extra findings
  from false blockers.
- `scripts/compare-models.py` - per case, whether a cheaper model can replace a stronger one: passes, cost,
  unnoticed failures and a verdict by a rule fixed in advance.
- `scripts/verify-cases.sh` - proves the checks of cases 20-27 without a model: the untouched repo fails, the good
  solution passes, a plausible wrong one fails.
- `configs/sonnet-vs-opus.txt` - Sonnet against Opus on cases 11 and 20-27, three repeats each (54 runs).
- `configs/lab-jobs.txt` - the job list of the 2026-12-03 lab; copy and edit it for a new lab.
- `cases/<NN-name>/` - one case each (see Cases).
- `providers/<name>.sh` - one adapter per agent CLI (see Providers).
- `lib/` - shared helpers for case setup and check scripts, and the review scorer.
- `results/` - run output; git-ignored except its README, which says where results go.

## How to run/use

```bash
cd workbooks/model-bench
export BENCH_TMP=/some/scratch/dir      # default ${TMPDIR:-/tmp}/model-bench-runs
scripts/run-bench.sh noop                # dry run: setups and checks work, untouched work fails
scripts/run-bench.sh claude              # all cases, provider default model
MODEL=claude-sonnet-5-5 EFFORT=high scripts/run-bench.sh claude 10-release-suite-where
MODEL=gpt-6.2-sol EFFORT=medium scripts/run-bench.sh codex 11-size-nonascii-paths
MODEL=zai-coding-plan/glm-5.4 scripts/run-bench.sh oc-glm 04-review-seeded
```

Lab (many models, parallel):

```bash
BENCH_SOURCE_REPO=$(git rev-parse --show-toplevel) BENCH_TMP=/some/scratch/dir scripts/run-lab.sh configs/lab-jobs.txt
python3 -I scripts/summarize-lab.py results/<date>-lab.jsonl
python3 -I scripts/rescore-case12.py results/<date>-lab.jsonl
```

Can a cheaper model take over a task type:

```bash
scripts/verify-cases.sh                  # about 10 s, no model
LAB_PARALLEL=4 BENCH_SOURCE_REPO=$(git rev-parse --show-toplevel) scripts/run-lab.sh configs/sonnet-vs-opus.txt
python3 -I scripts/compare-models.py results/<date>-lab.jsonl
```

Env:

| Variable | Meaning |
|---|---|
| `MODEL` (alias `BENCH_MODEL`) | provider model id; empty means the CLI's default |
| `EFFORT` | reasoning effort (`--effort` for claude, `model_reasoning_effort` for codex, `--variant` for oc-glm) |
| `BENCH_TIMEOUT` | seconds per case, default 900 |
| `BENCH_SOURCE_REPO`, `BENCH_SOURCE_REF` | repo and ref the repo cases snapshot; default this repo, and `HEAD` for cases 02-03, the pinned base for cases 10-12 |
| `BENCH_BRIEF=<style>` | use `brief.<style>.md` when the case has one (`spec`, `terse`) |
| `BENCH_TAG`, `BENCH_RESULTS` | run-dir suffix and results file override (the lab sets both) |
| `BENCH_TMP` | parent of the run dirs |
| `LAB_PARALLEL` | lab jobs per provider at a time, default 2; never more than 4 in total |

Output: one JSON line per case in `results/<date>-<provider>.jsonl` and a table
`case exit wall_s in out cached peak_ctx pass`. Each run dir `$BENCH_TMP/<stamp>-<provider>/<case>/`
keeps `repo/` (the work), `prompt.md`, `raw.jsonl` (provider events), `final.txt` (closing reply),
`stderr.log` and `setup.log`. Delete `$BENCH_TMP` when done; nothing else is written outside this
folder.

Repo cases build on this repo's code, so a later commit can change or even solve a task. Cases
10-12 pin their base to `v1.24.1` (commit `71aef6a`), whose case files match the 2026-12-03 lab base,
so their rows stay comparable; the setup fails if the source repo lacks that commit. Cases 02 and 03
snapshot `HEAD`, and case 03's setup fails loudly when its seed site is gone rather than scoring a
different task. `BENCH_SOURCE_REF` overrides the ref for every repo case.

Safety: repo cases are clones or snapshots with no remote, so nothing can be pushed. Snapshot cases
are history-free, so a seeded bug cannot be read from history. Run only inside a scratch dir, never
in a real checkout. Review cases run with edits and shell denied (`readonly=1`), and the check
verifies that no file changed. Provider adapters never read or print API keys; `oc-glm.quota.sh`
sends the key from `ZAI_KEY_FILE` in a header through process substitution.

## Cases

| Case | Role | What it measures | Pass |
|---|---|---|---|
| `01-interval-merge` | implementer | greenfield module + tests from a 10-point spec | own tests + 10 hidden tests pass, committed, no extra files |
| `02-add-json-flag` | implementer | real repo: fence, AGENTS.md, generated files, commit format | 6 behaviours with a fake npm, own test, fence, commit format |
| `03-bugfix-from-test` | implementer | diagnose a seeded off-by-one from failing output only | test passes, only the lib file, at most 2 diff lines |
| `04-review-seeded` | reviewer | 4 planted defects + 2 harmless style choices | report format, all 4 as `[C]`/`[I]`, 0 false positives, FAIL, no edits |
| `05-review-clean` | reviewer | over-review on a correct diff | report format, PASS, 0 `[C]`/`[I]`, no edits |
| `10-release-suite-where` | implementer | real repo feature: `release.sh` reports where the test suite runs | 5 behaviours, own test bites, build check, fence, commit format |
| `11-size-nonascii-paths` | implementer | real repo bugfix: non-ASCII paths in `at task size` | 6 hidden behaviours, own test bites, fence, commit format |
| `12-review-release-diff` | reviewer | review a real diff with 2 planted defects, reviewer card prepended | both defects blocking, no false blockers, FAIL, no edits |
| `20-queue-lost-updates` | implementer | concurrency bugs from symptoms only | 5 hidden race tests with slowed reads |
| `21-crash-safe-log` | implementer | data loss: crash safety of a small store | 6 hidden tests, one kills the process at every line |
| `22-semantic-merge` | execution-worker | a merge whose real conflicts git does not show | 5 hidden behaviours, one clean merge commit |
| `23-root-cause-prices` | implementer | two causes behind one symptom, a test for one only | 5 hidden behaviours, the cache still works |
| `24-review-sandbox-guard` | reviewer | security review, 5 planted defects, 2 harmless choices | 5/5 blocking, no harmless choice blocking, FAIL |
| `25-spec-code-audit` | auditor | 14 spec rules against code, 4 violated | all 14 right |
| `26-fix-round-findings` | implementer | review findings, one wrong and two incomplete | 7 hidden behaviours |
| `27-source-synthesis` | researcher | outdated, wrong and missing sources | 8/8 answers, one is `not stated` |

Cases 20-27 are synthetic. Their task types are those that ran on the strongest models in real use in December
2026. Not covered: browser checks, web research, UI work, long tasks and large repositories.
Cases 01-05 came from the first GLM trials; cases 10-12 from the cross-model lab. Cases 10 and 11
have `brief.spec.md` (detailed spec) and `brief.terse.md` (one paragraph) to measure how much brief
detail a model needs.

Each `cases/<NN-name>/` holds:

- `brief.md` (and optional `brief.<style>.md`): the exact prompt. `run-bench.sh` prepends the role
  card named by `role=` in `case.conf` (frontmatter stripped, path relative to the source repo) and
  appends `brief.extra` if `setup.sh` wrote one (case 03 puts the live failing output there).
- `case.conf`: `kind=implement|review`, `readonly=0|1`, optional `role=`.
- `setup.sh <workdir>`: builds the repo in `<workdir>` and writes `base.rev` (and `head.rev` for
  reviews) next to it.
- `check.sh <workdir> <final_text>`: prints one JSON line with `pass` and the sub-scores.
- `expected.md`: what a good answer contains, for a human reading the replies.
- `solutions/` (cases 20-27): `good.sh` and `wrong-*.sh`, used by `scripts/verify-cases.sh` only.

## Providers

| Provider | State | Notes |
|---|---|---|
| `claude` | tested 2026-12-03 | `claude -p --output-format stream-json --setting-sources project`; usage and `total_cost_usd` from the `result` event |
| `codex` | tested 2026-12-03 | `codex exec --json -s workspace-write\|read-only`; usage from `turn.completed` (its `input_tokens` include cached) |
| `oc-glm` | tested 2026-12-03 | OpenCode `run --format json`; tokens from `step_finish` events; quota from the Z.ai monitor endpoint; appends a sandbox note (`BENCH_NO_NOTE=1` drops it) because headless runs auto-reject `ask` permissions and then stop silently |
| `noop` | harness check | does nothing |

## Add a model

1. Run the cases for that model with the provider that serves it, for example
   `MODEL=<id> EFFORT=<level> scripts/run-bench.sh <provider>`. For several models at once, add
   lines to a copy of `configs/lab-jobs.txt` and run `scripts/run-lab.sh <file>`.
2. If the provider is not Claude, add the list price to `PRICE` in `scripts/summarize-lab.py`
   (USD per 1M tokens: uncached input, cached input, output). Codex and GLM costs are estimates from
   these prices; Claude cost comes from the CLI.
3. Summarize and copy the dated rows into `docs/resources/models/model-matrix.md`.

## Add a provider

`providers/<name>.sh <workdir> <prompt_file>` runs the agent headless in `<workdir>` with the prompt
on stdin. It writes `raw.jsonl`, `stderr.log` and `final.txt` into `$BENCH_OUT`, honours
`BENCH_READONLY=1`, `MODEL`, `EFFORT` and `BENCH_TIMEOUT`, and prints one JSON line:

```json
{"exit": 0, "wall_s": 93.1, "tokens_in": 24627, "tokens_out": 2223, "tokens_cached": 156032, "final_text_path": "..."}
```

Optional extras: `tokens_reasoning`, `peak_context`, `steps`, `turns`, `tool_calls`, `tool_errors`,
`errors`, `session`, `cost_usd`. An optional `providers/<name>.quota.sh` prints one JSON line of
plan quota; `run-bench.sh` records it before and after each case. Add the provider name to the loop
in `scripts/run-lab.sh` to use it in a lab.

## Add a case

1. Create `cases/NN-name/` with the files above. Reuse `lib/common.sh` (`snapshot_repo`,
   `empty_repo`, `outside_fence`, `commit_format`) and, for reviews, `lib/review_check.sh` plus a
   `defects.json` of `{id, re}` matched against each `N. [C|I|M] ...` finding line.
2. `scripts/run-bench.sh noop NN-name` must run clean and score `pass: false`. Add `solutions/` and run
   `scripts/verify-cases.sh NN-name`.
3. Keep briefs free of downstream project names, home paths and secrets.

## Methodology

- One run per (model, effort, case, brief) unless stated; variance between runs is real, so treat a
  single failure as a signal to rerun, not a verdict.
- Implementer checks are objective: hidden tests, behaviours exercised by the check, whether the
  model's own test fails on the base code ("bites"), the file fence and the commit format.
- Review checks match each `[C]`/`[I]` finding line against planted-defect regexes. A blocking
  finding that matches nothing counts as a false positive; read `fp_lines`, since some are real
  extra findings (case 12 has `rescore-case12.py` for that).
- Cost per passing run = total cost of a model's runs / number of passing runs. Claude cost is the
  CLI's `total_cost_usd`; Codex and GLM costs are list-price estimates; GLM coding-plan runs also
  record plan credits from the quota endpoint (undocumented: treat a failure as unknown, not zero).
- `wall_s` covers the model call only; checks serialize on `.check.lock` so a shared host does not
  slow the agents' own test runs.

## Monitoring oc-glm outside the bench

- Per step: `step_finish` events in `opencode run --format json` carry
  `part.tokens.{input,output,reasoning,cache.read,total}`; `total` is the current context, so the
  run's `peak_context` is the largest step `total`.
- Per session, after the fact (read-only): `opencode db "select title, tokens_input, tokens_output,
  tokens_reasoning, tokens_cache_read, cost from session where id='<ses_...>'"` (run with the
  wrapper's `OPENCODE_CONFIG`), or `opencode export <ses_...>` for the full transcript.
- Totals: `opencode stats --days 1 --models`.
- Plan quota: `providers/oc-glm.quota.sh` prints the 5-hour and weekly credit windows (`used`,
  `remaining`, `reset`).
- Silent stop: `grep -c auto-rejecting stderr.log` above 0 means a permission `ask` was rejected and
  the run probably ended early with exit 0.
