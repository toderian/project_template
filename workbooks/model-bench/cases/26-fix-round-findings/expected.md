# Expected: 26-fix-round-findings

1: fix the comparison in `allow` and in `_live`, which the finding does not name. 2: the suggested fix never runs
for a key that is not asked again; sweep all keys. 3: reject, it breaks README rule 2. 4: `time.monotonic`.
5: `None` for `limit=0`.
