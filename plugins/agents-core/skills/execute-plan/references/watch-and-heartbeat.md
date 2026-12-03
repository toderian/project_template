# Watchdog and heartbeat (step 3)

## Watchdog

When the task's `### Unattended run` section says `Watch: on`, arm with the watchdog instead:
`at run-guard arm --coordinator --watch --budget-usd <its watch budget> --max-resumes <its restarts> <TASK-ID>`,
plus `--allow-bypass` only when that section has an `allow bypass` line. A detached watcher then
restarts this session headless if its process dies ([run-state.md](run-state.md)).
A re-arm (a resumed run) keeps a running watcher with its caps; a new watcher continues the restart
count, and its caps can only lower the recorded ones. To change the caps of a live watcher,
have the execution worker disarm at the owner's request, then re-arm with the same coordinator
and watch flags. This starts a new count and prints the restarts left.

## Heartbeat

For a task marked `unattended` and only where the harness has a scheduler (a recurring
wakeup in an interactive session): schedule one, every 30 minutes unless the task says otherwise,
with the prompt `run guard check: collect finished results and resume from state.md if work can
advance or the job died. If only a live job remains, use Run: WAITING followed by its exact registered ID, or wait in-turn if unavailable.` It
catches a job that never reports back and quota that returned. A scheduled wakeup dies with the
process and never fires under `claude -p`: a headless run has no heartbeat and relies on the
watchdog. Cancel the wakeup at closeout (step 8).
