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
| Claude | Opus 5.6 | 4 / 20 | 2026-12-26 | vendor |
| Claude | Sonnet 5.6 | 2 / 10 | 2026-12-26 | vendor |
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

Default roles for small slices (about 50 changed lines or less). Model defaults in the model policy
and agent cards should match this table. The bench rows rest on single runs (see Lab results
2026-12-03): treat them as first readings, and run 3 samples per config before changing a default.

| Role | Default | Alternatives | Avoid | Checked | Source |
|---|---|---|---|---|---|
| Implementer, mechanical or from a detailed spec | Sonnet 5.5 medium | budget: Haiku 5.5 medium (about 14x cheaper, 3x slower); cross-family: gpt-6.1-terra medium | high effort by default (no gain over medium, +40% cost) | 2026-12-03 | bench, research |
| Implementer, logic fix | Sonnet 5.5 medium | cross-family: gpt-6.1-terra medium | GLM 5.4 (silent stop, timeouts) | 2026-12-03 | bench |
| Reviewer | Sonnet 5.5 medium | second reviewer: gpt-6.2-sol or gpt-6.1-terra medium (cross-family); Haiku 5.5 as a cheap first pass | a reviewer weaker than the author as the only reviewer | 2026-12-03 | bench, research |
| Merge, concurrency fix, first root-cause attempt, fix round, spec audit, security review of a small module, synthesis of given sources | Sonnet 5.6 medium (merge: low) | Opus 5.6 after a failed check | Opus by default (twice the cost, no more passes) | 2026-12-26 | bench (n=3) |
| Data loss, crash safety | Opus 5.6 medium | - | Sonnet 5.6 without a strong check: its one failure passed its own tests | 2026-12-26 | bench (n=3) |
| Planning, hard debugging, third fix round | Opus 5.5 (high effort untested by the bench) | - | Opus as the default for small slices (cost, and a confident false blocker in review) | 2026-12-03 | research, bench |
| Background work funded by plan quota (small isolated implementation, extra review) | GLM 5.3 | - | GLM 5.4 until its sandbox and timeout issues are rechecked; GLM on repo tasks of about 15 min or more | 2026-12-03 | bench |

## Findings

| Finding | Checked | Source |
|---|---|---|
| Cost per solved task: Sonnet 5.5 at high effort solves 87.6% at $0.11 per solved task. Opus 5.5 at low effort solves 87.4% at $0.12; at medium effort 92.8% at $0.22. Sonnet 5.5 high is the cheapest way to Opus-low quality; pay for Opus medium only when the extra 5 points matter. | 2026-12-03 | research |
| Cross-family review finds different bugs than same-family review, so a second reviewer from another family adds coverage. The reviewer must be at least as strong as the author: a weaker reviewer misses what a stronger author got subtly wrong. | 2026-12-03 | research, bench |
| High effort bought nothing over medium on small slices: Sonnet 5.5 high passed the same cases as medium at about +40% cost. | 2026-12-03 | bench (n=1) |
| The brief element that decided pass/fail was `Examples:` with the exact expected output line: case 10 passed 8/8 with it (spec brief) and 1/3 without it (terse brief). `Tests:` and `Interface:` hints changed nothing measurable. | 2026-12-03 | bench (n=1) |
| Commit format lands only when the brief states it: Claude and GLM committed in the repo format on spec briefs, never on terse ones. Codex cannot commit under `workspace-write` (`.git` is read-only). | 2026-12-03 | bench |
| GLM 5.4 as reviewer: found 4/4 planted defects with 0 false positives (case 04) and 2/2 on the real diff (case 12). | 2026-12-03 | bench |
| GLM 5.4 as implementer: good on small fenced tasks; on repo tasks it hit the 900 s timeout twice and once wrote outside the workdir, was rejected by the sandbox and ended silently with exit 0 and no edits. | 2026-12-03 | bench |
| GLM via OpenCode carries about 22k tokens of harness overhead per run, before any task content, and takes 250-900 s per repo run. | 2026-12-03 | bench |
| GLM coding-plan cost: 12-30 credits per small run, so one 5-hour window (12,000 credits) fits about 400 to 1,000 small runs. The 2026-12-03 lab (8 GLM runs on cases 10-12) used about 520 credits of the 5-hour window. | 2026-12-03 | bench |
| Codex runs read 0.3-1.4M cached tokens each and took 1.5-3x Claude's wall time. | 2026-12-03 | bench |

### Lab results 2026-12-03

First readings: 31 live runs, 1 sample per config, on 3 real cases of this repo at the `v1.24.1`
code (`workbooks/model-bench/configs/lab-jobs.txt`). Case 10 is mechanical (`release.sh` dry run
says where the suite runs), case 11 a logic fix (git-quoted non-ASCII paths in `task_size`), case 12
a review of a real `release.sh` diff with 2 planted defects. Checks are objective: hidden
behaviours, the model's own test passes and fails on the base file, file fence, `build.py --check`.
No rate limits were hit.

Costs marked `*` are list-price estimates from token counts (USD per 1M tokens, in / out / cached:
gpt-6.2-sol 2 / 10 / 0.10, gpt-6.1-terra 1 / 5 / 0.05, gpt-6.2-astra 8 / 40 / 0.40, GLM 5.3
1.40 / 4.40 / 0.26; GLM 5.4 has no API price yet, so GLM 5.3's rates are assumed). GLM runs were
paid from the coding plan, not per token. Claude costs are the CLI's `total_cost_usd`.

Results, as result / wall seconds / USD:

| Config | 10 spec | 11 spec | 12 review | 10 terse | 11 terse |
|---|---|---|---|---|---|
| Opus 5.5 medium | pass / 106 / 0.29 | pass / 68 / 0.33 | 2/2 found, 1 false blocker / 0.31 | | |
| Sonnet 5.5 medium | pass / 77 / 0.11 | pass / 55 / 0.17 | pass, 2/2 / 0.12 | fail, 4/5 / 0.14 | pass / 67 / 0.11 |
| Sonnet 5.5 high | pass / 113 / 0.16 | pass / 66 / 0.18 | pass, 2/2 / 0.17 | | |
| Haiku 5.5 medium | pass / 264 / 0.011 | not run | pass, 2/2 / 0.010 | | |
| gpt-6.2-sol medium | pass / 153 / 0.17* | pass / 109 / 0.12* | pass, 2/2 / 0.10* | pass / 454 / 0.32* | pass / 282 / 0.22* |
| gpt-6.1-terra medium | pass / 212 / 0.09* | pass / 88 / 0.06* | pass, 2/2 / 0.03* | | |
| gpt-6.2-astra high | not run | pass / 143 / 0.50* | not run | | |
| GLM 5.4 | pass / 763 / 0.35* | fail, silent stop / 0.19* | pass, 2/2 / 0.23* | fail, timeout, 4/5 | pass (timed out after the fix) |
| GLM 5.3 | pass / 250 / 0.21* | pass / 581 / 0.35* | pass, 2/2 / 0.19* | | |

Review (case 12): every reviewer found both planted defects as blocking and returned FAIL. Extra
findings the auto-score counted were real gaps in the diff's own test (hand-audited with
`scripts/rescore-case12.py`), except one Opus claim that was false. gpt-6.1-terra gave the thinnest
review and missed the test gap.

Cost per passing run, all runs:

| Config | Passes | USD per pass |
|---|---|---|
| Haiku 5.5 medium | 3/3 | 0.011 |
| gpt-6.1-terra medium | 3/3 | 0.058* |
| Sonnet 5.5 medium | 4/5 | 0.164 |
| Sonnet 5.5 high | 3/3 | 0.170 |
| gpt-6.2-sol medium | 5/5 | 0.186* |
| GLM 5.3 | 3/3 | 0.248* |
| Opus 5.5 medium | 2/3 | 0.460 |
| GLM 5.4 | 3/5 | 0.472* |
| gpt-6.2-astra high | 1/1 | 0.502* |

Sonnet 5.5 medium was the fastest config on every case.

Recommended defaults from this lab (first readings, n=1): implementer Sonnet 5.5 medium, budget
Haiku 5.5 medium, cross-family gpt-6.1-terra medium; reviewer Sonnet 5.5 medium with gpt-6.2-sol or
gpt-6.1-terra medium as second reviewer; Opus 5.5 only for hard work or a third fix round; GLM 5.3
for quota-funded background work, not GLM 5.4 for now. The Best for what table above carries them.

### Lab results 2026-12-26

Sonnet 5.6 against Opus 5.6 on the task types that ran on Opus most in real use: 54 runs, 3 per cell, cases 11 and
20-27 (`workbooks/model-bench/configs/sonnet-vs-opus.txt`), effort `medium` (case 22 `low`). Cost and time are means.

| Case | Sonnet | Opus | Sonnet USD / s | Opus USD / s |
|---|---|---|---|---|
| 11 routine fix | 3/3 | 3/3 | 0.24 / 49 | 0.51 / 57 |
| 20 concurrency | 3/3 | 3/3 | 0.16 / 190 | 0.32 / 58 |
| 21 crash safety | 2/3 | 3/3 | 0.34 / 133 | 0.82 / 278 |
| 22 semantic merge | 3/3 | 3/3 | 0.16 / 28 | 0.27 / 28 |
| 23 root cause | 3/3 | 3/3 | 0.13 / 27 | 0.25 / 26 |
| 24 security review | 3/3 | 3/3 | 0.15 / 38 | 0.26 / 37 |
| 25 spec audit | 3/3 | 3/3 | 0.08 / 11 | 0.17 / 11 |
| 26 fix round | 3/3 | 3/3 | 0.13 / 25 | 0.25 / 28 |
| 27 source synthesis | 3/3 | 3/3 | 0.09 / 12 | 0.16 / 8 |

- The one failure: a store in the old format opened, took a write, and refused the next open. Sonnet's own tests passed.
- One set with Sonnet first and Opus after a failure costs $1.76; Opus only costs $2.99. This assumes that the failure
  is noticed.
- Two checks were corrected after the runs and the saved runs scored again. Case 24 counted "`cache_name` has no
  tests" as a false alarm (two Sonnet runs, one Opus run). Case 21 could not read one valid log format (one Opus run).
- Limits: small synthetic tasks and three runs per cell. Both models passed nearly everything, so the cases do not
  separate them on hard work. Long sessions, large repositories, UI work and live web research were not tested.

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
