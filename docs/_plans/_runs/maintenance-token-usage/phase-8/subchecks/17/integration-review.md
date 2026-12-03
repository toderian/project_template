# Independent canonical routing integration review

## Verdict: FAIL

On the normal final gate, a valid working catalog was converted into invalid bytes in the driver's private-index package. The public phase-only then final flow returned success and dispatched the peer against invalid staged catalog content. Earlier checks covered individual phases and final repair, but not the initial final package and its cached reuse. Validate the exact final packaged tree with the same bounded typed validator before first final dispatch and before reusing its evidence. Preserve the existing review and revision requirements and all existing dispatch limits. Prefer one shared verification point over additional scattered guards.

Combined 27-file candidate source tree 87ad17461e0d6accd07b068d95538bdd1ef81bee. Prior isolated repair re-review passed in its stated scope.
