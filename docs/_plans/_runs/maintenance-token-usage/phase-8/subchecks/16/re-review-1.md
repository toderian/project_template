# Independent final-status re-review

## Verdict: FAIL

A final approval recorded working catalog bytes X. Staging those same bytes later produced final unknown even though the driver reused that approval without another review. An index difference from HEAD alone does not establish a difference from the approved contents. Check the actual relevant staged and working bytes against the saved approved bytes with bounded local reads. Preserve conservative pending or unknown for genuinely changed, divergent or unverifiable data. The earlier stale-content controls passed.
