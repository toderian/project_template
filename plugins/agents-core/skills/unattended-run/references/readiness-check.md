# Readiness check: what passes each line

Detail of SKILL.md step 2.

| Check | Passes when |
|---|---|
| Plan | every phase has a checklist, acceptance criteria and checks with exact commands; no `TBD`, open question or undecided option anywhere in the chain |
| Dependencies | every `Blocked by` is inside the chain and ordered before its dependant, or already done |
| Decision points | you searched the files for every place that says ask, confirm, approve, decide or "owner", every `Work mode: ask`, every `blocked` / `parked` row of an existing run state; each one is answered now or answered in step 3 |
| Access | a harmless probe of every external system the checks use succeeds now: remote hosts, APIs, containers, lab locks, credentials, free disk and memory |
| Permissions | the commands the plan needs run without a permission prompt in this session, and none of them is one the safety hooks block |
| Autonomy | the effective autonomy level covers every action in the plan; each action above it is listed as owner-only |
| Shared resources | no other session or job holds what the run needs (a lab, a checkout, a port), or the plan says how to wait for it |
| Duration | every long step has a timeout and runs in the background with a named way to notice it finished or died |
| Recovery | the run state is committed per phase, so a session that dies resumes from disk |
| Notification | `git config agents.notifyCommand` or `AGENTS_NOTIFY_CMD` is set, `at notify "unattended run: test" </dev/null` ran, and the owner confirms the message arrived. Without it a blocked run waits unseen: record that as a named gap |
