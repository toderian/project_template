# Initial independent routing integration review

## Verdict: FAIL

The combined source tree `87ad17461e0d6accd07b068d95538bdd1ef81bee` accepted a normal or reused final without revalidating the checked private-index package. A separately reproduced historical waiter case allowed the gate to select a weaker proof type than the task declared. The final-package and historical-proof repairs preserve their original independent three-round gates. See subchecks 17 and 13 for the reproductions and verdicts.
