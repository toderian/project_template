# Re-validate the remaining plan (step 5.12)

A plan is written before the evidence exists. Each closed phase adds evidence, and some remaining
steps stop paying for themselves. A costly step that proves what a test already proved wastes a lab
slot, a device or an hour. This step finds those steps and drops them on the record.

## When

- After a row closes (step 5.11).
- After a scope change (step 1 normalization, a `Ruling:` that moves work between phases).
- Before any step marked `Cost: high`, and before any deploy, lab, device or e2e step expected to
  take over ~10 minutes, whether marked or not.
- At the start of final validation (step 6).

## How

For each remaining unchecked step and acceptance criterion:

1. Name the outcome it proves. An activity criterion ("run the soak test") proves the outcome the
   task needs from it ("jobs finish under their deadline at peak load"); reason from that outcome.
2. Check its `Needed-if:` condition against the diff so far (`git diff <base_rev>`). False means the
   step's risk is out of reach.
3. Check whether existing evidence covers the outcome: a committed test, a recorded check output, a
   review verdict in `_runs/<TASK-ID>/`. Name the file or commit.
4. Drop the step only when 2 or 3 holds and none of the rules below forbids it.

Never dropped:

- a step marked `Required`;
- a security check or a data-migration check;
- a step that is the only evidence for an acceptance criterion;
- a step the owner asked for by name.

## Record

Write one `Decision:` line in `state.md` per dropped step, in the run-state format:

```text
Decision: drop <step> — dropped — why: <outcome> covered by <evidence>; risk not reached because <reason> — cost if wrong: <what a missed defect would cost>
```

Then rewrite the item in the task file as `- [~] Dropped: <step> — <evidence>`. Keep the original
text after `Dropped:` so `agents-tasks:verify-task` can match it to its `Decision:` line. The ledger
counts `[~]` as resolved.

Example (generic):

```text
Decision: drop lab soak test (phase 3) — dropped — why: deadline outcome covered by tests/scheduler/test_peak_load.py in 4f2a9c1; risk not reached because Needed-if "the diff changes the job scheduler" is false (diff touches only the report formatter) — cost if wrong: one late report under peak load
```

```markdown
- [~] Dropped: Soak test on the lab rig — Needed-if false; covered by tests/scheduler/test_peak_load.py (4f2a9c1)
```

Under a supervisor, a kept `Cost: high` step that needs a lab asks with `at sup need <resource>
--minutes <n> --reason 'Needed-if holds: <evidence>'`; the supervisor denies a lab request for a
dropped step or one whose reason does not name the condition.

When nothing is dropped, write nothing. When a step stays because a rule forbids dropping it, it
runs; do not ask the owner whether to run it.
