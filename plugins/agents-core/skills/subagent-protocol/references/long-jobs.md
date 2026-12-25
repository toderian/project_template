# Long jobs: after the job is started

Detail of SKILL.md §"Long jobs".

- The execution worker arranges one completion notification. The parent waits on that notification and
  dispatches the same thread, or a fresh one in the cases of `agents-core:dispatch-first`, with a small brief to read the result and take the next step.
- Split the fix from its proof. When the change takes minutes and its proof takes a long job (a conflict
  resolution, a one-line fix, a version bump), the brief asks for the change and its targeted tests only,
  and the subagent returns with the result. The parent reports that result to the owner, then starts the
  long proof as a job. One brief that orders both keeps a one-minute answer waiting for the whole suite.
- A step that needs several jobs gets one subagent per job result, not one subagent for the whole
  step. Brief it with paths, never with the history of earlier steps.
