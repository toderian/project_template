# Ask everything: standing questions, playback, grilling

Detail of SKILL.md step 3.

## Standing questions

- **Asked every time, each through `agents-core:ask` with its recommended default:**
  1. Lane cap for the night, for a plan with independent phases (`at task run --lanes N`). Recommend 2.
  2. The model refuses, or a safety classifier stops a step. Recommend running that one phase on the
     other harness (`at task run <TASK-ID> --phase N --harness codex --retry-blocked`), else park it.
  3. Another session holds a shared resource (a lab, a port). Recommend waiting up to N minutes (name N),
     then stopping only a process the run itself started (an orphan of an earlier worker of the same
     pack), else park.

  For a fenced, reviewed run (phases with `Files:` and a review per phase, as in a supervised pack), also:

  4. **Fence overrun:** a phase needs a file outside its `Files:`. Recommend: allowed for named
     neighbours (the same module, its tests) when the reviewer signs off, recorded in the run notes;
     park when it reaches another task's fence or another repo.
  5. **A review rejects a default:** a critical or important finding contradicts a `Defaults:` line.
     Recommend: take the reviewers' version when it is stricter than the default and inside the fence,
     and log a `Decision:`; park when it widens scope or is looser.
  6. **A found defect or an unrelated red check at the end:** recommend capturing it as an inbox idea
     with the evidence, and closing the task when its own criteria pass and the red check is the same
     on the base branch; park when the task caused it. A review finding tagged `(adjacent)` or
     `(pre-existing)` is never this question: it is a follow-up, filed at closeout.

  Each answer is one `Defaults:` line; `at sup ready --pack` warns when one of 3-6 has none.

## Playback and grilling

1. **Play it back.** Per phase, tell the owner in two or three sentences what you will build and what
   they will see when it is done: the files or screens that change, the behaviour before and after,
   what you will leave alone. A wrong picture shows here, while it costs one sentence to correct.
2. **Grill the task** with `agents-core:grilling`: treat the plan as the design tree and question
   every branch the playback or your walk left open, each question with your recommended answer,
   until the owner confirms the shared understanding. Authorisation questions go in the same rounds.
