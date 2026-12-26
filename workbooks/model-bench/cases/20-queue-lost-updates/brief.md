# Task: jobs run twice or disappear when several workers share the queue

`jobqueue/` is a job queue that several worker processes share through one JSON file. With one worker it
is fine. With several, operators see: jobs that vanish, two workers running the same job, and a job shown
as done while a worker is still running it. The existing tests pass. Find the causes and fix them.

## Guarantees the queue must give
1. A job that `enqueue` returned stays in the file, with a unique id, whatever other processes do.
2. A job is held by at most one worker. It goes to another worker only after `requeue_stale` released it.
3. `complete(job_id, worker)` by a worker that does not hold the job now raises `NotOwner` and changes nothing.
4. The same holds for threads of one process that share a `Queue`.

## Files (fence)
- `jobqueue/`, `tests/`. Nothing else.

## Interface
Public names, signatures and the JSON file format stay as they are. `store.load` and `store.save` stay the
only functions that read and write the job file. Standard library only.

## Checks
`python3 -m unittest -q` passes. Add tests for what you fix. Do not commit.
