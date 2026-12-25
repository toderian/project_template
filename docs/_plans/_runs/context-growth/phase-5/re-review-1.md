## Status: DONE
## Verdict: PASS
## Findings: 0 (C:0 I:0 M:0)
Report: docs/_plans/_runs/context-growth/phase-5/re-review-1.md

## Evidence
Paths below: `hook` = `plugins/agents-core/hooks/require-subagent-status.sh`, `tests` = `plugins/agents-core/hooks/tests/test-hooks.sh`.

- F1 closed: `hook:189-192` saves a long status-less reply and names the saved path in the refusal.
  - No loop: a second stop exits 0 at `hook:177-181`, before the refusal, so there is one send-back at most. This relies on `stop_hook_active`, as the existing status refusal does.
  - Path only after a confirmed save: the message sits behind `over_cap && save_reply`. `save_reply` sets `OUT` only after a successful write (`hook:80-86`).
  - Failed save: nothing is added, so `hook:184-188` and `exit 2` behave as before.
  - `Report:` wording (observation, not counted): `hook:191` does not literally say "resend in full". It only exempts such briefs from "do not retype it: reply with the block". A subagent that still sends the block alone would leave a short report file. The long reply is nevertheless kept at the saved path.
  - A full resend passes on the second stop: the report file is written (`hook:147-160`), then `cap_pass` saves a copy and warns (`hook:118`).
- F2 closed: `plugins/agents-core/skills/dispatch-first/SKILL.md:72` says 15 lines.
- F5 closed: `plugins/agents-core/skills/subagent-protocol/SKILL.md:69-75`.
  - Read alone it matches the hook: one send-back (`hook:116-123`), the second stop saves and passes (`hook:118`), and a failed save or missing agent id passes whole (`hook:119`).
  - `references/dispatch-details.md:74-83` keeps only the save locations and the request made of types without a status block. Neither is stated in the bullet, so no rule sits in both.
- F6 closed: `docs/_plans/_runs/context-growth/phase-5/report.md:20` says no `Report:` path condition played a part. I did not check that claim against the removed lines, which are outside the read list.
- F7 closed: `tests:1390-1397` arms a run whose only row is `committed` and requires the reply saved under that run's `replies/`.
- New tests with the fix removed (judged by reading; no tests run):
  - `tests:1372-1382`, saved and named: all 4 would fail, with no file and no `Saved:` line.
  - `tests:1372-1382`, status-only second reply: all 4 would fail, with a file count of 0 instead of 1.
  - `tests:1385-1388`, private modes: would fail, since umask 022 gives 0644 and 0755.
  - `tests:1367-1369`, failed save names no path: passes without the fix by design. It fails if the path message is printed without a successful save.
  - `tests:1390-1397`, done run: passes without this fix round, as the implementer's report states. It pins existing behaviour and would fail if done runs stopped being capped.
- New defects from the fix: none Critical or Important found. The follow-ups file was not opened, being outside the read list.