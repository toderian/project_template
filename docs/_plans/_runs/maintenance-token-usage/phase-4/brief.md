# Scripted maintenance usage in task reports and doctor

Plan step 1. Extend the opt-in task report and add a read-only doctor query for a named task. Use synthetic translation receipts and transcripts in temporary checkouts.

## Evidence and acceptance

- Take the observed session identity and launch checkout from the actual scripted Claude invocation. Link counted responses to that session, checkout and receipt time interval, including a resumed interval.
- Count a measured assistant response once across repeated content blocks or transcript copies. Report ordinary input, cache reads, cache writes and output using Claude's field meanings. Retain the existing provider-reported cost and its coverage.
- Preserve visible uncertainty for legacy receipts, failed or cancelled jobs without measurable responses, incomplete counts and ambiguous ownership. Missing native task and child linkage leaves usage unattributed. Record role totals without emitting prompts, tool contents or raw transcript lines.
- Show requested and observed routing by role and the nearest-rank p50 and p95 request input for uniquely attributable, measured responses. Show measurement coverage alongside each distribution.
- For an identifiable Claude compaction boundary, report the recorded pre-compaction and post-summary counts and the first subsequent request input when its receipt and transcript ancestry establish ownership. Mark missing or ambiguous samples unknown.
- Preserve existing Codex accounting and ordinary report and doctor paths. Explicit `at doctor --usage TASK-ID` reads one run and prints its metrics. A diagnostic query leaves reports and run state untouched.
- Exercise a synthetic Codex translation that drops a placeholder, fails intermediate review, undergoes repair, and passes re-review, followed by a required scripted Claude final verdict. Include an interrupted reservation with unknown usage. Check both public commands against the same issued receipts.

## Files and checks

Use the existing driver, receipt writer, usage reader and task report under `plugins/agents-core/lib/`. The doctor entry point lives in `at.py`. Percentile calculations live in `task_usage_distribution.py` and Claude boundary matching in `task_usage_compaction.py`. Exercise `scripts/tests/test_task_report.py`, the affected scripted-driver cases in `test_task_run.py`, `test_task_usage_distribution.py`, `test_task_usage_compaction.py` and `test_translation_usage.py`. Register new tests in `scripts/tests/run-all.sh` and update existing README usage guidance.

Verify duplicate blocks, interval boundaries, malformed records, conflicting ownership, mismatched checkout or session, and missing telemetry. Use public task report and doctor commands on disposable data. Run affected tests, then `bash scripts/tests/run-all.sh` through the repository commit gate.

The translation fixture emits five completed dispatch receipts and one interrupted reservation at the production receipt writer. It supplies simulated provider observations, timestamps and responses. Separate synthetic records cover Claude compaction. Real CLI telemetry, native dispatch and child ownership, cross-task shared coordinator attribution and Codex compaction boundaries need separate evidence. Matched live savings trials need a preset spend ceiling.

Phase diff base is `d27aeee`. Resolve review policy against the original trusted run base `825f1d1` for both hub and code. At preparation the phase policy requires no extra provider and permits three repair rounds. Obtain independent specification, quality and security review for the session and transcript boundary. Capture the review-policy coverage token again on the implemented tree immediately before dispatching reviewers.
