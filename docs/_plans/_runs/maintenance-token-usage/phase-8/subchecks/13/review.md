# Initial integration review

## Verdict: FAIL

The integrated public phase-only translation fixture returned success and accepted its gate, but emitted checks=[] and no check_proof. A public wait-check on the exact phase, gate and base returned exit 1 and status unknown/no_committed_result. The provider guard correctly forbids arbitrary shell checks and the observer currently requires one. Preserve both authority constraints by recording a typed built-in check that actually ran.
