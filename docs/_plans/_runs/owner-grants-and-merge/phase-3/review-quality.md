## Status: DONE
## Verdict: PASS
## Findings: 5 (C:0 I:1 M:4)
1. [I] plugins/agents-core/hooks/run-guard.sh:243-246,268-275: a run that is strict only because of a grant record has no `Owner only:` line. `owner_only_stop` then always returns 1, so no BLOCKED can ever pass. Case: the owner types `allow merge GRD-1` on an attended task with no section. The agent needs deploy credentials and writes `Run: BLOCKED owner-only: deploy`. The guard sends it back 5 times, each time with a hint pointing at a line that does not exist. On the 6th stop it lets it through as GAVE_UP, whose notice is generic and never relays the reason (line 119). Fix: when a strict task has no `Owner only:` line, match against the default line ("code-repo merge (unless granted), release, deploy, anything that loses data or evidence"). Also add a grant-only `owner-only:` test; today line 1140 checks only `exit=2`.
2. [M] run-guard.sh:271: the PR-URL branch of the merge pattern is not anchored, so it is checked before the owner-only match. Case: in a strict run, `Run: BLOCKED owner-only: release: notes in https://github.com/o/r/pull/12` matches its `Owner only:` item, but it is sent back as a merge 5 times, then becomes GAVE_UP. The plan does say "any BLOCKED naming a PR", and the cap bounds the damage, so it is never sent back forever. Still, consider testing the owner-only match before the URL branch.
3. [M] run-guard.sh:271: the pattern `^…merge([^a-z]|$)` also catches `Run: BLOCKED merge conflict in the lockfile: which side wins?`. That reason is sent back with the `at pr merge`/`at pr stack` hint, which does not apply to a conflict. The cap bounds it (same GAVE_UP loss as finding 1). No negative test covers it.
4. [M] run-guard.sh:338-353: after the `strict` hint, the send-back still prints the generic `Run: BLOCKED <what only the owner can decide>` line. In a strict run that contradicts the hint just above it. Also, a strict run sent back for a missing Run: line never sees the owner-only form, because SEND_BACK is set only for BLOCKED. Each such retry costs one of the 5 send-backs.
5. [M] hooks/tests/test-hooks.sh:1152-1154: the cap loop runs `env "${TYPED_ENV[@]}"` without `-u AGENTS_SUPERVISOR`, unlike `typed_hook`. When the suite runs inside a supervised worker, the strict check is skipped and the stop is let through as BLOCKED, so the test fails for the wrong reason. It may also write events into the real supervisor. `unset AGENTS_SUPERVISOR` comes only at line 1318.
## Evidence
- test-hooks.sh run: `Summary: 592 passed, 0 failed` (1m45s).
- Regressions with no section and no grant: DECL_KIND/DECL_TEXT moved but are computed the same way (:263-264). WAITING is untouched. A non-strict BLOCKED adds one `at grant show` call per task target, at most 5 s each, failing open. Line 1138 together with the sess-k send-backs at 1143-1148 shows the marker is open.
- Quoting: `at` gets its args through an array (`at_bounded`) and nothing is evaled. `marker_targets` strips CR and handles a last line with no newline. `compgen -G` treats glob characters in the repo path as a pattern; this is read-only, so no harm.
- Fail-open: `rc != 1` means let through, which covers timeout 124 and error 2 (:253). If `grant show` times out, STRICT stays unset. Tested at 1156-1165; the timing test fails if `timeout` is missing (30 s sleep vs < 9 s).
- Send-back counting: merge and strict send-backs fall through to the COUNT block. Tested at 1149 (count 1) and 1154 (GAVE_UP after 5).
- `grant show` format: at.py:1717-1719 prints `(merge: …`/`(level: …`. A revoked merge also counts as a record, which matches the brief ("any grant record").
- DONE list: awk fields $3 and $2 match the `Merge pending: <url>` and `Merged: <url>` layout. Tests at 1167-1175 cover the count, the listed PRs, and that the merged PR is excluded.
- Docs: execute-plan SKILL.md is 428 lines (budget 500). run-state.md and unattended-run read clearly and match the code.
- Size: run-guard.sh +118, 218 changed lines in total against a ~200 target, justified in size.md. Acceptable.
- Consequences 1: no signatures changed; `notify_owner` now reads the global `MERGE_NOTE`, which is set only on the DONE path.
- Consequences 2: `owner_only_match` (grants.py:295) matches only whole items, and the generic data-loss item needs `data-loss: <x>`. Both are tested.
- Consequences 3: the new paths read task files, state files and the grant store (read-only) and write only `.status` and `.count`.
- Consequences 4: the URL and merge-word match outranks a matched owner-only item (finding 2).
- Consequences 5: on GAVE_UP the reason survives only in `.status`, not in the notice (findings 1-3).
- Consequences 6: line 1140 would not catch finding 1, and no test catches finding 3.

Report: docs/_plans/_runs/owner-grants-and-merge/phase-3/review-quality.md