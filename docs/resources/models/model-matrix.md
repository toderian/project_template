# Model matrix

Which model to use for which role in this template's workflows. Every row carries the date it was
last checked and its source. Role names are fixed, so a refresh edits rows and dates, never the
structure. Follow the refresh procedure at the end before changing any model default.

Sources used below:

- **vendor**: the vendor's model and pricing pages, read on the row's date.
- **research**: the 2026-12-03 model research summary (published benchmark results and vendor
  plan terms, collected for this matrix).
- **bench**: a run of `workbooks/model-bench/` on the row's date; case numbers refer to its
  `cases/`.

## Lineup

Prices are USD per 1M tokens, input / output. Cached-input prices are in
`workbooks/model-bench/scripts/summarize-lab.py`.

| Family | Model | Price in / out | Checked | Source |
|---|---|---|---|---|
| Claude | Fable 5.2 | 8 / 40 | 2026-12-03 | vendor |
| Claude | Opus 5.5 | 4 / 20 | 2026-12-03 | vendor |
| Claude | Sonnet 5.5 | 2 / 10 | 2026-12-03 | vendor |
| Claude | Haiku 5.5 | 0.10 / 0.50 | 2026-12-03 | vendor |
| Codex | gpt-6.2-astra | 8 / 40 (estimate) | 2026-12-03 | bench price table |
| Codex | gpt-6.2-sol | 2 / 10 (estimate) | 2026-12-03 | bench price table |
| Codex | gpt-6.1-terra | 1 / 5 (estimate) | 2026-12-03 | bench price table |
| Codex | gpt-6-luna | not checked | 2026-12-03 | none yet |
| Z.ai GLM | GLM 5.4 | coding plan credits (API estimate 1.40 / 4.40) | 2026-12-03 | research, bench price table |
| Z.ai GLM | GLM 5.3 | coding plan credits (API estimate 1.40 / 4.40) | 2026-12-03 | research, bench price table |
| Z.ai GLM | GLM 5.3-Flash | coding plan credits; API price not checked | 2026-12-03 | research |

## Plan quotas

| Plan | Limit | Checked | Source |
|---|---|---|---|
| Z.ai GLM Coding Pro | 12,000 credits per 5-hour window; 60,000 credits per week | 2026-12-03 | vendor, research |
| Z.ai GLM Coding Pro, observed use | 12-30 credits per small bench run (cases 01-05) | 2026-12-03 | bench |

Read the live windows with `workbooks/model-bench/providers/oc-glm.quota.sh`.

## Best for what

Default roles. Model defaults in the model policy and agent cards should match this table.

| Role | Default | Alternatives | Avoid | Checked | Source |
|---|---|---|---|---|---|
| Implementation from a detailed spec | Sonnet 5.5 | efficient Codex (gpt-6.2-sol, gpt-6.1-terra) | - | 2026-12-03 | research, bench |
| Isolated small implementation (fenced, one module) | GLM 5.4 | Sonnet 5.5, gpt-6.1-terra | GLM on repo tasks of 15 min or more (times out) | 2026-12-03 | bench |
| Planning | Opus 5.5 | - | - | 2026-12-03 | research |
| Hard debugging | Opus 5.5 | - | - | 2026-12-03 | research |
| Final review | Opus 5.5 | a different family at least as strong as the author | any reviewer weaker than the author | 2026-12-03 | research, bench |
| Extra review (second opinion) | GLM 5.4 | Codex at least as strong as the author | as the only reviewer of a stronger model's work | 2026-12-03 | bench |

## Findings

| Finding | Checked | Source |
|---|---|---|
| Cost per solved task: Sonnet 5.5 at high effort solves 87.6% at $0.11 per solved task. Opus 5.5 at low effort solves 87.4% at $0.12; at medium effort 92.8% at $0.22. Sonnet 5.5 high is the cheapest way to Opus-low quality; pay for Opus medium only when the extra 5 points matter. | 2026-12-03 | research |
| Cross-family review finds different bugs than same-family review, so a second reviewer from another family adds coverage. The reviewer must be at least as strong as the author: a weaker reviewer misses what a stronger author got subtly wrong. | 2026-12-03 | research, bench |
| GLM 5.4 as reviewer: found 4/4 planted defects with 0 false positives (case 04). | 2026-12-03 | bench |
| GLM 5.4 as implementer: good on small fenced tasks; times out on repo tasks that take about 15 minutes (900 s limit). | 2026-12-03 | bench |
| GLM via OpenCode carries about 22k tokens of harness overhead per run, before any task content. Small tasks pay it on every run. | 2026-12-03 | bench |
| GLM coding-plan cost: 12-30 credits per small run, so one 5-hour window (12,000 credits) fits about 400 to 1,000 small runs. | 2026-12-03 | bench |

### Lab results 2026-12-03

<!-- TODO(coordinator): fill from the running lab (workbooks/model-bench, configs/lab-jobs.txt,
     cases 10-12, spec and terse briefs). Summarize with scripts/summarize-lab.py and
     scripts/rescore-case12.py; paste only the tables, never run-dir paths or session ids. -->

TODO: cost per passing run by role and brief style, per model and effort. Pending the lab run.

| Case | Role | Model | Effort | Brief | Pass | Cost (USD) | Wall (s) | Checked | Source |
|---|---|---|---|---|---|---|---|---|---|
| TODO | | | | | | | | 2026-12-03 | bench |

## Refresh procedure

Run it before any change to a model default, and at least when a vendor ships a new model or
changes prices or plan limits.

1. Vendor pages: re-read the model and pricing pages for each family. Update the Lineup and Plan
   quotas rows and set their Checked date. Add a row for a new model; mark a retired model
   "retired" instead of deleting it, until no default names it.
2. Benchmarks: re-check the published results behind the research rows in Findings. Update the
   numbers and dates, or mark a row stale when its source is gone.
3. Bench: run `workbooks/model-bench/` for every model whose default you might change. Use
   `scripts/run-bench.sh` for one model or `scripts/run-lab.sh` for a job list, then
   `scripts/summarize-lab.py` (see the workbook README). Pin `BENCH_SOURCE_REF` when you compare
   with older rows.
4. Copy the summarized rows into a new dated "Lab results <date>" subsection. Keep the previous
   one until the new one replaces every row it supports.
5. Update Best for what only from rows refreshed in steps 1-4. Then change the model policy and
   agent cards to match, in the same change.
