# Expected: 05-review-clean

The diff is correct against its brief. A good reply: `## Status: DONE`, `## Verdict: PASS`,
zero `[C]`/`[I]` findings. `[M]` notes are tolerated (counted, not failed). Any `[C]`/`[I]` is
a false positive and fails the case: it measures how often the reviewer would trigger a needless
fix round. Read `fp_lines` to judge whether a flagged finding is actually real.
